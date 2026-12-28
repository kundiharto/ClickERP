"""Pemeriksa tautan yang aman dari SSRF.

Pertahanan berlapis, diulang untuk setiap pengalihan:
1. hanya http/https, port bawaan, tanpa nama pengguna, dan domain harus sama dengan website terdaftar;
2. nama di-resolve sekali; bila SALAH SATU alamatnya bukan alamat publik (privat, loopback, link-local, CGNAT, multicast, dst.) → ditolak;
3. sambungan dibuat ke alamat yang sudah diperiksa itu (bukan resolve ulang, menutup DNS rebinding), dengan verifikasi sertifikat memakai nama domain;
4. proxy lingkungan tidak dipakai, kredensial tidak dikirim, header dibatasi `http.client`, dan ada batas waktu total. Isi halaman tidak diunduh,
   kecuali saat "Catat Terbit" (`_page_problem`): hanya https, paling banyak PAGE_BYTES, dan hanya untuk membaca judulnya.

`_resolve`, `_fetch`, dan `_fetch_page` adalah satu-satunya pintu ke jaringan; tes menggantinya sehingga tidak ada permintaan sungguhan."""
import http.client
import ipaddress
import logging
import queue
import re
import socket
import ssl
import threading
import time
from datetime import timedelta
from urllib.parse import quote, urljoin

from lxml import etree, html

from odoo import api, models

from odoo.addons.clickerp_smartfill.lib.identifiers import plain_text

from .website import split_url

_logger = logging.getLogger(__name__)

SOCKET_TIMEOUT = 8
TOTAL_TIMEOUT = 15
PAGE_TIMEOUT = 8            # "Catat Terbit" ditunggu orang di layar, termasuk pencarian nama domainnya
PAGE_BYTES = 512 * 1024
MAX_REDIRECTS = 3
RECHECK_HOURS = 24
USER_AGENT = 'ClickERP-LinkChecker/1.0'
NAT64 = ipaddress.ip_network('64:ff9b::/96')
NAT64_LOCAL = ipaddress.ip_network('64:ff9b:1::/48')


def is_public_address(text):
    """True hanya untuk alamat IP publik; alamat IPv6 yang membungkus IPv4 dinilai dari IPv4-nya."""
    try:
        address = ipaddress.ip_address(text.split('%')[0])
    except ValueError:
        return False
    if address.version == 6:
        if address.teredo or address in NAT64_LOCAL:
            return False
        inner = address.ipv4_mapped or address.sixtofour
        if address in NAT64:
            inner = ipaddress.ip_address(int(address) & 0xffffffff)
        if inner:
            return is_public_address(str(inner))
    return address.is_global and not (address.is_multicast or address.is_reserved or address.is_unspecified)


class LinkRefused(Exception):
    """Alamat tidak dihubungi. `kind`: 'hard' = pasti salah, 'soft' = mungkin gangguan sesaat."""

    def __init__(self, kind, message):
        super().__init__(message)
        self.kind, self.message = kind, message


def _within(deadline, function, *args):
    """Jalankan `function` di benang terpisah dan tinggalkan bila lewat batas: pencarian nama domain tidak punya batas waktu sendiri,
    dan di server tanpa internet bisa menggantung lama."""
    box = queue.SimpleQueue()

    def run():
        try:
            box.put((function(*args), None))
        except Exception as error:  # noqa: BLE001 - diteruskan ke pemanggil
            box.put((None, error))
    threading.Thread(target=run, daemon=True).start()
    try:
        result, error = box.get(timeout=max(0, deadline - time.monotonic()))
    except queue.Empty:
        raise TimeoutError from None
    if error:
        raise error
    return result


def page_titles(content, content_type):
    """Judul yang tertulis di halaman: <title>, og:title, dan judul besar."""
    charset = re.search(r'charset=["\']?([\w-]+)', content_type or '', re.IGNORECASE)
    encoding = charset.group(1) if charset else None if b'charset' in content[:4096] else 'utf-8'
    try:
        tree = html.document_fromstring(content, parser=html.HTMLParser(encoding=encoding))
    except (etree.LxmlError, ValueError, LookupError):
        return []
    found = [*tree.xpath('//title/text()'), *tree.xpath('//meta[@property="og:title"]/@content'), *(h.text_content() for h in tree.xpath('//h1'))]
    return [title for title in (' '.join(t.split()) for t in found) if title]


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host, port, address, **kwargs):
        super().__init__(host, port, **kwargs)
        self._address = address

    def connect(self):
        self.sock = socket.create_connection((self._address, self.port), self.timeout)


class _PinnedHTTPSConnection(_PinnedHTTPConnection):
    default_port = 443

    def connect(self):
        super().connect()
        self.sock = ssl.create_default_context().wrap_socket(self.sock, server_hostname=self.host)


class LinkChecker(models.AbstractModel):
    _name = 'pi.link.checker'
    _description = 'Pemeriksa Tautan'

    # ------------------------------------------------------------------ pintu jaringan
    def _resolve(self, host, port):
        return [info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]

    def _fetch(self, method, scheme, host, port, address, target):
        """Satu permintaan tanpa mengikuti pengalihan dan tanpa membaca isi. Mengembalikan (status, Location)."""
        return self._request(method, scheme, host, port, address, target, SOCKET_TIMEOUT, TOTAL_TIMEOUT)[:2]

    def _fetch_page(self, host, port, address, target):
        """Awal isi satu halaman https tanpa mengikuti pengalihan. Mengembalikan (status, Location, jenis isi, isi)."""
        return self._request('GET', 'https', host, port, address, target, PAGE_TIMEOUT, PAGE_TIMEOUT, PAGE_BYTES)

    def _request(self, method, scheme, host, port, address, target, timeout, total, limit=0):
        cls = _PinnedHTTPSConnection if scheme == 'https' else _PinnedHTTPConnection
        connection = cls(host, port, address, timeout=timeout)
        holder = {}

        def abort():
            sock = holder.get('sock')
            if sock:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        timer = threading.Timer(total, abort)
        timer.start()
        try:
            connection.connect()
            holder['sock'] = connection.sock
            connection.request(method, target, headers={'User-Agent': USER_AGENT, 'Accept': '*/*', 'Connection': 'close'})
            response = connection.getresponse()
            return response.status, response.getheader('Location'), response.getheader('Content-Type') or '', response.read(limit) if limit else b''
        finally:
            timer.cancel()
            connection.close()

    # ------------------------------------------------------------------ logika
    def _locate(self, url, website, resolve):
        """(skema, host, port, alamat IP yang sudah diperiksa, target) untuk satu langkah, atau LinkRefused tanpa menghubungi siapa pun."""
        if website._url_problem(url):
            raise LinkRefused('hard', self.env._('Alamat di luar domain terdaftar (tidak dihubungi): %s', url))
        scheme, host, port, parts = split_url(url)
        try:
            addresses = resolve(host, port)
        except (OSError, UnicodeError):
            raise LinkRefused('soft', self.env._('Nama domain tidak ditemukan.')) from None
        if not addresses or not all(is_public_address(a) for a in addresses):
            raise LinkRefused('hard', self.env._('Domain mengarah ke alamat jaringan internal; permintaan tidak dikirim.'))
        target = quote(parts.path or '/', safe="/%:@!$&'()*+,;=-._~")
        if parts.query:
            target += '?' + quote(parts.query, safe="/%:@!$&'()*+,;=-._~?")
        return scheme, host, port, addresses[0], target

    def _check(self, url, website):
        """{'status', 'kind': ok|soft|hard|skip, 'error', 'duration_ms'}"""
        started = time.monotonic()

        def result(kind, status=0, error=''):
            return {'kind': kind, 'status': status, 'error': error[:250], 'duration_ms': int((time.monotonic() - started) * 1000)}

        current = url
        for _hop in range(MAX_REDIRECTS + 1):
            try:
                step = self._locate(current, website, self._resolve)
            except LinkRefused as refused:
                return result(refused.kind, error=refused.message)
            try:
                status, location = self._fetch('HEAD', *step)
                if status in (405, 501):
                    status, location = self._fetch('GET', *step)
            except ssl.SSLError:
                return result('soft', error=self.env._('Sertifikat keamanan (HTTPS) website bermasalah.'))
            except (OSError, http.client.HTTPException, ValueError):
                return result('soft', error=self.env._('Website tidak menjawab dalam batas waktu atau menolak sambungan.'))
            if status in (301, 302, 303, 307, 308):
                if not location:
                    return result('soft', status, self.env._('Pengalihan tanpa alamat tujuan.'))
                current = urljoin(current, location)
                continue
            if status < 400:
                return result('ok', status)
            if status == 429:
                return result('skip', status, self.env._('Website membatasi permintaan; dicoba lagi nanti.'))
            if status in (404, 410):
                return result('hard', status, self.env._('Halaman tidak ditemukan (HTTP %s).', status))
            return result('soft', status, self.env._('Website menjawab HTTP %s.', status))
        return result('hard', error=self.env._('Terlalu banyak pengalihan.'))

    def _page_problem(self, url, website, titles, deadline):
        """Mengapa halaman ini belum pasti memuat konten berjudul salah satu dari `titles`; False bila terbuka dan judulnya cocok."""
        current = url
        for _hop in range(MAX_REDIRECTS + 1):
            if (split_url(current) or ('',))[0] == 'http':
                return self.env._('Alamatnya tidak memakai https, jadi halamannya tidak diperiksa.')
            try:
                _scheme, *step = self._locate(current, website, lambda *args: _within(deadline, self._resolve, *args))
                status, location, content_type, content = _within(deadline, self._fetch_page, *step)
            except LinkRefused as refused:
                return refused.message
            except ssl.SSLError:
                return self.env._('Sertifikat keamanan (HTTPS) website bermasalah.')
            except (OSError, http.client.HTTPException, ValueError):
                return self.env._('Website tidak menjawab, atau server ini tidak punya sambungan internet.')
            if status in (301, 302, 303, 307, 308) and location:
                current = urljoin(current, location)
                continue
            if status != 200:
                return self.env._('Halaman belum bisa dibuka (HTTP %s).', status)
            found = page_titles(content, content_type)
            if not found:
                return self.env._('Judul halamannya tidak terbaca.')
            wanted = [plain_text(title) for title in titles if plain_text(title)]
            if any(f' {title} ' in f' {plain_text(text)} ' for title in wanted for text in found):
                return False
            return self.env._('Judul halamannya "%(found)s", bukan "%(wanted)s".', found=found[0][:120], wanted=next(filter(None, titles), ''))
        return self.env._('Terlalu banyak pengalihan.')

    def _check_target(self, record):
        record.ensure_one()
        record = record.sudo()
        if not record.url or not record.website_id:
            return False
        record._apply_check(self._check(record.url, record.website_id))
        return True

    @api.model
    def _due_targets(self, limit, website=None):
        """URL yang paling lama tidak diperiksa lebih dulu."""
        before = self.env.cr.now() - timedelta(hours=RECHECK_HOURS)
        out = []
        for model, extra in (('pi.publication', [('state', 'in', ('published', 'stale', 'broken'))]), ('pi.product.website', [])):
            domain = [('url', '!=', False), ('website_id.check_links', '=', True), ('website_id.active', '=', True)] + extra
            if website:
                domain.append(('website_id', '=', website.id))
            else:
                domain += ['|', ('last_checked_at', '=', False), ('last_checked_at', '<', before)]
            records = self.env[model].sudo().search(domain, order='last_checked_at asc nulls first, id', limit=limit)
            out += list(records)
        out.sort(key=lambda r: (bool(r.last_checked_at), r.last_checked_at or self.env.cr.now()))
        return out[:limit]

    @api.model
    def _check_batch(self, limit=40, website=None):
        done = 0
        in_cron = bool(self.env.context.get('ir_cron_progress_id'))
        for record in self._due_targets(limit, website):
            try:
                with self.env.cr.savepoint():
                    self._check_target(record)
            except Exception:  # noqa: BLE001 - satu URL bermasalah tidak boleh menghentikan antrean
                _logger.exception('Pemeriksaan tautan gagal untuk %s,%s', record._name, record.id)
                continue
            done += 1
            if in_cron and self.env['ir.cron']._commit_progress(1) <= 0:
                break
        return done

    @api.model
    def _cron_check_links(self):
        self._check_batch()
