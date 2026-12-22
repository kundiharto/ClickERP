"""Pemeriksa tautan yang aman dari SSRF.

Pertahanan berlapis, diulang untuk setiap pengalihan:
1. hanya http/https, port bawaan, tanpa nama pengguna, dan domain harus sama dengan website terdaftar;
2. nama di-resolve sekali; bila SALAH SATU alamatnya bukan alamat publik (privat, loopback, link-local, CGNAT, multicast, dst.) → ditolak;
3. sambungan dibuat ke alamat yang sudah diperiksa itu (bukan resolve ulang, menutup DNS rebinding), dengan verifikasi sertifikat memakai nama domain;
4. proxy lingkungan tidak dipakai, isi halaman tidak pernah diunduh, header dibatasi `http.client`, dan ada batas waktu total.

`_resolve` dan `_fetch` adalah satu-satunya pintu ke jaringan; tes menggantinya sehingga tidak ada permintaan sungguhan."""
import http.client
import ipaddress
import logging
import socket
import ssl
import threading
import time
from datetime import timedelta
from urllib.parse import quote, urljoin

from odoo import api, models

from .website import split_url

_logger = logging.getLogger(__name__)

SOCKET_TIMEOUT = 8
TOTAL_TIMEOUT = 15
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
        cls = _PinnedHTTPSConnection if scheme == 'https' else _PinnedHTTPConnection
        connection = cls(host, port, address, timeout=SOCKET_TIMEOUT)
        holder = {}

        def abort():
            sock = holder.get('sock')
            if sock:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        timer = threading.Timer(TOTAL_TIMEOUT, abort)
        timer.start()
        try:
            connection.connect()
            holder['sock'] = connection.sock
            connection.request(method, target, headers={'User-Agent': USER_AGENT, 'Accept': '*/*', 'Connection': 'close'})
            response = connection.getresponse()
            return response.status, response.getheader('Location')
        finally:
            timer.cancel()
            connection.close()

    # ------------------------------------------------------------------ logika
    def _check(self, url, website):
        """{'status', 'kind': ok|soft|hard|skip, 'error', 'duration_ms'}"""
        started = time.monotonic()

        def result(kind, status=0, error=''):
            return {'kind': kind, 'status': status, 'error': error[:250], 'duration_ms': int((time.monotonic() - started) * 1000)}

        current = url
        for _hop in range(MAX_REDIRECTS + 1):
            problem = website._url_problem(current)
            if problem:
                return result('hard', error=self.env._('Alamat di luar domain terdaftar (tidak dihubungi): %s', current))
            scheme, host, port, parts = split_url(current)
            try:
                addresses = self._resolve(host, port)
            except (OSError, UnicodeError):
                return result('soft', error=self.env._('Nama domain tidak ditemukan.'))
            if not addresses or not all(is_public_address(a) for a in addresses):
                return result('hard', error=self.env._('Domain mengarah ke alamat jaringan internal; permintaan tidak dikirim.'))
            target = quote(parts.path or '/', safe="/%:@!$&'()*+,;=-._~")
            if parts.query:
                target += '?' + quote(parts.query, safe="/%:@!$&'()*+,;=-._~?")
            try:
                status, location = self._fetch('HEAD', scheme, host, port, addresses[0], target)
                if status in (405, 501):
                    status, location = self._fetch('GET', scheme, host, port, addresses[0], target)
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
