"""Registri website (Data Architecture §4.16). Hanya website yang terdaftar di sini yang boleh dicatat URL-nya dan diperiksa tautannya."""
import ipaddress
import re
import unicodedata
from urllib.parse import quote, unquote, urlsplit

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

CMS_TYPES = [('manual', 'Manual / lainnya'), ('wordpress', 'WordPress'), ('odoo_website', 'Website ClickERP'), ('other', 'Platform lain')]
LIVE = ('published', 'stale', 'broken', 'unpublish_requested')     # keadaan publikasi yang halamannya masih bisa dibuka orang
BLOCKED_SUFFIXES = ('.local', '.localhost', '.internal', '.lan', '.home', '.intranet', '.arpa')


def slugify(text, limit=80):
    text = unicodedata.normalize('NFKD', text or '').encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')[:limit]


def normalize_host(host):
    """Nama host huruf kecil, tanpa titik akhir, dalam bentuk ASCII (IDNA). Kosong bila tidak sah."""
    host = (host or '').strip().rstrip('.').lower()
    if not host:
        return ''
    try:
        return host.encode('idna').decode('ascii')
    except UnicodeError:
        return ''


def host_key(host):
    """`www.contoh.com` dan `contoh.com` dianggap website yang sama."""
    return host[4:] if host.startswith('www.') else host


def split_url(url):
    """(skema, host, port, urlsplit) atau None bila alamat tidak sah atau berpotensi dibaca berbeda oleh alat lain."""
    url = (url or '').strip()
    if not url or len(url) > 2000 or '\\' in url or any(ord(c) <= 32 or ord(c) == 127 for c in url):
        return None
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme not in ('http', 'https') or '@' in parts.netloc or '%' in parts.netloc:
        return None
    host = normalize_host(parts.hostname)
    if not host:
        return None
    if port not in (None, {'http': 80, 'https': 443}[scheme]):
        return None
    return scheme, host, port or (443 if scheme == 'https' else 80), parts


def host_is_public_name(host):
    """Nama domain publik: ada titik, bukan alamat IP (termasuk bentuk angka), bukan akhiran jaringan lokal."""
    if '.' not in host or ':' in host or host.endswith(BLOCKED_SUFFIXES):
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return not host.rsplit('.', 1)[-1].isdigit() and not host.rsplit('.', 1)[-1].startswith('0x')


def url_key(url):
    """Pembanding alamat: skema, `www.`, garis miring penutup, dan huruf besar pada domain tidak membedakan halaman."""
    parsed = split_url(url)
    if not parsed:
        return (url or '').strip()
    parts = parsed[3]
    return host_key(parsed[1]) + (unquote(parts.path).rstrip('/') or '/') + (f'?{parts.query}' if parts.query else '')


class Website(models.Model):
    _name = 'pi.website'
    _description = 'Website Terdaftar'
    _order = 'name'

    name = fields.Char('Nama Website', required=True, help='Nama yang dikenal tim, mis. "Situs Utama" atau "Toko Alat Ukur".')
    base_url = fields.Char('Alamat Dasar', required=True,
                           help='Mis. https://www.contoh.co.id. Semua URL publikasi harus berada di domain ini, dan hanya domain ini yang diperiksa tautannya.')
    article_path = fields.Char('Folder Artikel', help='Bagian alamat sebelum slug, mis. "artikel" untuk https://www.contoh.co.id/artikel/cara-kerja. '
                                                      'Dipakai saat mengusulkan alamat halaman. Kosong = slug langsung setelah alamat dasar.')
    host = fields.Char('Domain', compute='_compute_host', store=True, index=True)
    cms_type = fields.Selection(CMS_TYPES, 'Platform', default='manual', required=True,
                                help='Informasi saja. Pada tahap ini URL dicatat manual; belum ada pengiriman otomatis ke platform mana pun.')
    language = fields.Char('Bahasa')
    owner_id = fields.Many2one('res.users', 'Penanggung Jawab', default=lambda s: s.env.user, domain=[('share', '=', False)],
                               help='Menerima tugas saat tautan rusak.')
    check_links = fields.Boolean('Periksa Tautan', default=True, help='Matikan bila website sedang dibangun ulang supaya tidak memunculkan peringatan palsu.')
    unverified_policy = fields.Selection([('warn', 'Peringatkan'), ('block', 'Tahan')], 'Angka Belum Terverifikasi', default='warn', required=True,
                                         help='Yang terjadi bila isinya memuat angka teknis yang belum diverifikasi. Peringatkan: tetap bisa terbit, angkanya disebutkan. '
                                              'Tahan: tidak bisa disalin atau dicatat terbit di website ini sampai angkanya diverifikasi. Halaman yang sudah tayang tidak berubah.')
    active = fields.Boolean(default=True)
    note = fields.Text('Kebijakan Publikasi & Catatan')
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company, required=True)
    mapping_ids = fields.One2many('pi.product.website', 'website_id', 'Halaman Produk')
    publication_ids = fields.One2many('pi.publication', 'website_id', 'Publikasi')
    broken_count = fields.Integer('Tautan Rusak', compute='_compute_broken')
    health = fields.Selection([('unknown', 'Belum diperiksa'), ('ok', 'Sehat'), ('problem', 'Ada tautan rusak')], 'Kesehatan', compute='_compute_broken')

    _host_unique = models.Constraint('unique(host, company_id)', 'Website dengan domain ini sudah terdaftar. Pakai yang sudah ada.')

    @api.depends('base_url')
    def _compute_host(self):
        for rec in self:
            parsed = split_url(rec.base_url)
            rec.host = host_key(parsed[1]) if parsed else False

    def _compute_broken(self):
        for rec in self:
            targets = [rec.mapping_ids.filtered('url'), rec.publication_ids.filtered(lambda p: p.state != 'unpublished' and p.url)]
            broken = len(targets[0].filtered(lambda m: m.link_state == 'broken')) + len(targets[1].filtered(lambda p: p.state == 'broken'))
            checked = any(t.last_checked_at for group in targets for t in group)
            rec.broken_count = broken
            rec.health = 'problem' if broken else 'ok' if checked else 'unknown'

    @api.constrains('base_url')
    def _check_base_url(self):
        for rec in self:
            parsed = split_url(rec.base_url)
            if not parsed or not host_is_public_name(parsed[1]):
                raise ValidationError(self.env._(
                    'Alamat "%s" tidak dapat didaftarkan. Isi alamat website publik, mis. https://www.contoh.co.id '
                    '(bukan alamat IP, localhost, port khusus, atau nama jaringan internal).', rec.base_url))

    def write(self, vals):
        if 'base_url' in vals:
            parsed = split_url(vals['base_url'])
            new_host = host_key(parsed[1]) if parsed else False
            for rec in self:
                if new_host != rec.host and (rec.mapping_ids.filtered('url') or rec.publication_ids.filtered('url')):
                    raise ValidationError(self.env._('Domain website "%s" tidak dapat diganti karena sudah ada URL tercatat. '
                                                     'Daftarkan website baru, lalu arsipkan yang lama.', rec.name))
        return super().write(vals)

    def _url_problem(self, url):
        """Mengapa `url` tidak boleh dicatat/diperiksa untuk website ini (False = sah)."""
        self.ensure_one()
        parsed = split_url(url)
        if not parsed:
            return self.env._('URL "%s" tidak sah. Salin alamat lengkap dari bilah alamat peramban, diawali http:// atau https://.', url)
        if host_key(parsed[1]) != self.host:
            return self.env._('URL "%(u)s" bukan bagian dari website %(w)s (domain %(d)s). Pilih website yang sesuai atau perbaiki URL.',
                              u=url, w=self.name, d=self.host)
        return False

    def _suggest_url(self, slug):
        """Usulan alamat halaman dari alamat dasar, folder artikel, dan slug (False bila belum bisa disusun)."""
        self.ensure_one()
        parsed = split_url(self.base_url)
        slug = '/'.join(filter(None, (slugify(part, None) for part in (slug or '').split('/'))))
        if not parsed or not slug:
            return False
        parts = [p.strip('/ ') for p in (parsed[3].path, quote(self.article_path or '', safe="/-._~"), slug)]
        url = '%s://%s/%s' % (parsed[0], parsed[3].netloc, '/'.join(filter(None, parts)))
        return False if self._url_problem(url) else url

    def _free_url(self, version):
        """Usulan alamat untuk versi ini, kosong bila sudah dipakai halaman lain supaya penulisnya memilih sendiri."""
        url = self._suggest_url(version.seo_slug)
        return False if self._url_clash(url, content=version.content_id) else url

    def _url_clash(self, url, content=None, product=None):
        """Nama halaman LAIN yang sedang memakai alamat ini, atau False. Beberapa produk boleh berbagi satu halaman, jadi antarbaris
        produk tidak dianggap bentrok; yang bentrok adalah konten lain, atau produk yang tidak dibahas konten di alamat itu."""
        self.ensure_one()
        if not url:
            return False
        key = url_key(url)
        pages = self.env['pi.publication'].sudo().with_context(active_test=False).search([('website_id', '=', self.id), ('state', 'in', LIVE), ('url', '!=', False)])
        for page in pages.filtered(lambda p: url_key(p.url) == key):
            if (content and page.content_id != content) or (product and product not in page.content_id.product_ids):
                return page.display_name
        if content:
            rows = self.env['pi.product.website'].sudo().search([('website_id', '=', self.id), ('url', '!=', False)])
            own = content.sudo().with_context(active_test=False).product_ids
            for row in rows.filtered(lambda r: url_key(r.url) == key and r.product_tmpl_id not in own):
                return row.display_name
        return False

    def _refuse_clash(self, url, **owner):
        name = self._url_clash(url, **owner)
        if name:
            raise UserError(self.env._('Alamat %(u)s sedang dipakai halaman "%(n)s". Pakai alamat lain, atau pindahkan halaman itu dulu.', u=url, n=name))

    def _slug_of(self, url):
        """Kebalikan `_suggest_url`: bagian alamat sesudah folder artikel, atau bagian terakhirnya. Kosong bila alamatnya tanpa nama halaman."""
        self.ensure_one()
        parsed, base = split_url(url), split_url(self.base_url)
        if not parsed or not base:
            return False
        path = unquote(parsed[3].path).strip('/')
        for folder in ('/'.join(filter(None, (base[3].path.strip('/'), (self.article_path or '').strip('/ ')))), base[3].path.strip('/')):
            if folder and path.startswith(folder + '/'):
                return path[len(folder) + 1:]
        return path.rsplit('/', 1)[-1] or False

    @api.model
    def _match_url(self, url):
        """Website aktif yang memiliki domain URL ini (kosong bila tidak terdaftar)."""
        parsed = split_url(url)
        if not parsed:
            return self.browse()
        return self.search([('host', '=', host_key(parsed[1]))], limit=1)

    def action_check_links(self):
        self.ensure_one()
        self.check_access('read')
        self.env['pi.link.checker']._check_batch(website=self, limit=30)
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
