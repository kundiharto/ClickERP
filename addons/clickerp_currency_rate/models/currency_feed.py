"""Kurs otomatis. Mengisi tabel kurs yang sudah dipakai faktur, biaya impor, dan Mesin Harga; tidak membuat tabel kurs kedua.

Aturan yang dijaga:
- kurs yang sudah ada pada suatu tanggal (diisi orang maupun otomatis) tidak pernah ditimpa;
- kurs yang meloncat jauh dari kurs terakhir ditahan sampai ada yang memeriksanya;
- bila sumber gagal, kurs terakhir tetap dipakai dan pengambilan dicoba lagi. Tidak diam-diam berpindah sumber."""
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import format_date
from odoo.tools.misc import formatLang

from ..lib import sources

_logger = logging.getLogger(__name__)
WINDOW_DAYS = 31        # hari ke belakang yang diisi saat pertama kali atau setelah server lama mati
JUMP_LIMIT = 0.20       # beda dari kurs terakhir yang dianggap tidak wajar
STALE_DAYS = 10         # libur panjang di Indonesia bisa lebih dari seminggu
FAIL_HOURS = 24
MANUAL_DAYS = 90


class CurrencyFeed(models.Model):
    _name = 'clickerp.currency.feed'
    _description = 'Kurs Otomatis'
    _inherit = ['mail.thread']
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, ondelete='cascade', default=lambda self: self.env.company.root_id)
    enabled = fields.Boolean('Ambil Otomatis', tracking=True,
                             help='Kurs diperiksa beberapa kali sehari. Bila dimatikan, kurs yang sudah tersimpan tetap ada dan Finance mengisinya sendiri.')
    source = fields.Selection([('bi', 'Bank Indonesia (kurs tengah)'), ('ecb', 'Bank Sentral Eropa')], 'Sumber', required=True, default='bi', tracking=True,
                              help='Kurs tengah Bank Indonesia adalah rata-rata kurs beli dan kurs jual transaksinya. Bank Sentral Eropa cocok bila '
                                   'mata uang yang Anda perlukan tidak ada di Bank Indonesia.')
    state = fields.Selection([('off', 'Mati'), ('new', 'Belum Diambil'), ('ok', 'Berjalan'), ('retry', 'Dicoba Lagi'), ('problem', 'Perlu Diperiksa')],
                             'Status', default='off', required=True, readonly=True, copy=False)
    last_check = fields.Datetime('Terakhir Diperiksa', readonly=True, copy=False)
    last_date = fields.Date('Kurs Terbaru', readonly=True, copy=False, help='Tanggal kurs otomatis terbaru yang tersimpan.')
    failing_since = fields.Datetime('Gagal Sejak', readonly=True, copy=False)
    message = fields.Text('Keterangan', readonly=True, copy=False)
    has_held = fields.Boolean('Ada Kurs Ditahan', readonly=True, copy=False)
    latest_rate_ids = fields.Many2many('res.currency.rate', string='Kurs Terakhir', compute='_compute_latest_rate_ids')

    _company_unique = models.Constraint('UNIQUE(company_id)', 'Pengaturan kurs otomatis untuk perusahaan ini sudah ada.')

    @api.constrains('company_id')
    def _check_company_id(self):
        for feed in self:
            if feed.company_id.sudo().parent_id:
                raise ValidationError(self.env._('Kurs berlaku untuk perusahaan induk beserta cabangnya. Atur kurs otomatis di perusahaan induknya.'))

    def write(self, vals):
        res = super().write(vals)
        if {'enabled', 'source'} & vals.keys():
            for feed in self:
                super(CurrencyFeed, feed).write({'state': 'new' if feed.enabled else 'off', 'message': False, 'failing_since': False, 'has_held': False})
        return res

    # ------------------------------------------------------------------ data pendukung
    @api.model
    def _today(self):
        return datetime.now(ZoneInfo('Asia/Jakarta')).date()

    def _currencies(self):
        return self.env['res.currency'].sudo().search([('id', '!=', self.company_id.currency_id.id)])

    def _rate_domain(self):
        return [('company_id', 'in', (False, self.company_id.id))]

    def _last_rate(self, currency):
        return self.env['res.currency.rate'].sudo().search([*self._rate_domain(), ('currency_id', '=', currency.id)], order='name desc, company_id', limit=1)

    @api.depends('company_id', 'last_check')
    def _compute_latest_rate_ids(self):
        for feed in self:
            feed.latest_rate_ids = self.env['res.currency.rate'].union(feed._last_rate(currency) for currency in feed._currencies())

    @api.model
    def _ensure_feeds(self, companies=None):
        """Buat pengaturan yang belum ada. Aktif sendiri untuk perusahaan Rupiah, kecuali kursnya selama ini diisi orang."""
        explicit = companies is not None
        companies = companies if explicit else self.env['res.company'].sudo().search([('parent_id', '=', False)])
        feeds = self.sudo()
        known = feeds.search([('company_id', 'in', companies.ids)]).company_id
        for company in companies - known:
            rupiah = company.currency_id.name == 'IDR'
            if not rupiah and not explicit:
                continue
            manual = self.env['res.currency.rate'].sudo().search_count([
                ('company_id', 'in', (False, company.id)), ('name', '>=', self._today() - timedelta(days=MANUAL_DAYS))], limit=1)
            enabled = rupiah and not manual
            feeds.create({'company_id': company.id, 'enabled': enabled, 'state': 'new' if enabled else 'off', 'source': 'bi' if rupiah else 'ecb'})
        return feeds.search([('company_id', 'in', companies.ids)])

    # ------------------------------------------------------------------ pengambilan
    @api.model
    def _cron_fetch(self):
        self._ensure_feeds()
        for feed in self.sudo().search([('enabled', '=', True)]):
            try:
                with self.env.cr.savepoint():
                    feed._fetch()
            except Exception:  # satu perusahaan yang gagal tidak menghentikan yang lain
                _logger.exception('Kurs otomatis gagal untuk perusahaan %s', feed.company_id.id)

    def _fetch(self, accept_jump=False):
        """Ambil kurs yang belum ada. → jumlah kurs baru. Kegagalan sumber dicatat, bukan dilempar."""
        self.ensure_one()
        feed = self.sudo()
        if not feed.try_lock_for_update():
            return 0    # sedang diambil oleh proses lain
        now, today = self.env.cr.now(), self._today()
        currencies = feed._currencies()
        if not currencies:
            feed._store_result('ok', self.env._('Belum ada mata uang asing yang aktif. Aktifkan dulu di Keuangan & Akuntansi ▸ Konfigurasi ▸ Mata Uang, misalnya USD.'))
            return 0
        last = {currency: feed._last_rate(currency) for currency in currencies}
        oldest = today - timedelta(days=WINDOW_DAYS)
        start = {currency: max(rate.name, oldest) if rate else oldest for currency, rate in last.items()}
        wanted = currencies.filtered(lambda currency: start[currency] <= today)
        if not wanted:
            feed._store_result('ok', False)
            return 0
        try:
            table = sources.cross_rates(feed.source, feed.company_id.currency_id.name, wanted.mapped('name'), min(start[c] for c in wanted), today)
        except sources.SourceError as error:
            since = feed.failing_since or now
            state = 'problem' if now - since >= timedelta(hours=FAIL_HOURS) else 'retry'
            feed._store_result(state, self.env._('Pengambilan terakhir gagal: %s. Kurs terakhir tetap dipakai dan akan dicoba lagi otomatis.', error), failing_since=since)
            return 0

        created, held, missing = 0, [], []
        for currency in wanted:
            days = {day: value for day, value in table.get(currency.name, {}).items() if start[currency] <= day <= today}
            if not days and not last[currency]:
                missing.append(currency.name)
            count, jump = feed._store_days(currency, days, accept_jump)
            created += count
            held += [jump] if jump else []
        notes = held[:]
        if missing:
            notes.append(self.env._('Tidak tersedia di sumber ini: %s. Isi kursnya sendiri di Keuangan & Akuntansi ▸ Konfigurasi ▸ Mata Uang, atau ganti sumbernya.', ', '.join(missing)))
        newest = feed._newest_auto_date()
        stale = newest and (today - newest).days > STALE_DAYS and len(missing) < len(wanted)
        if stale:
            notes.append(self.env._('Belum ada kurs baru sejak %s.', format_date(self.env, newest)))
        feed._store_result('problem' if held or stale else 'ok', '\n'.join(notes) or False, last_date=newest, has_held=bool(held))
        return created

    def _newest_auto_date(self):
        return self.env['res.currency.rate'].sudo().search(
            [*self._rate_domain(), ('clickerp_source', '!=', 'manual')], order='name desc', limit=1).name

    def _store_result(self, state, message, failing_since=False, **vals):
        self.write({'state': state, 'message': message, 'failing_since': failing_since, 'last_check': self.env.cr.now(), **vals})

    def _store_days(self, currency, days, accept_jump):
        """→ (jumlah tersimpan, keterangan kurs yang ditahan atau False)"""
        Rate = self.env['res.currency.rate'].sudo().with_company(self.company_id).with_context(clickerp_rate_feed=True)
        stored, held = 0, False
        for day in sorted(days):
            if Rate.search_count([*self._rate_domain(), ('currency_id', '=', currency.id), ('name', '=', day)], limit=1):
                continue
            value = float(days[day])
            before = Rate.search([*self._rate_domain(), ('currency_id', '=', currency.id), ('name', '<', day), ('name', '>=', day - timedelta(days=WINDOW_DAYS))],
                                 order='name desc, company_id', limit=1)
            # dibandingkan per 1 satuan mata uang asing, sama seperti yang dibaca pengguna
            if before and not accept_jump and abs(before.company_rate / value - 1) > JUMP_LIMIT:
                held = self.env._(
                    'Kurs %(currency)s tanggal %(day)s ditahan: %(new)s, padahal kurs terakhir %(old)s.', currency=currency.name, day=format_date(self.env, day),
                    new=self._money(1 / value), old=self._money(1 / before.company_rate))
                continue
            Rate.create({'name': day, 'currency_id': currency.id, 'company_id': self.company_id.id, 'company_rate': value, 'clickerp_source': self.source})
            stored += 1
        return stored, held

    def _money(self, amount):
        return formatLang(self.env, amount, currency_obj=self.company_id.currency_id)

    # ------------------------------------------------------------------ tombol
    def _notify(self, created):
        ok = self.state == 'ok'
        text = self.env._('%s kurs baru tersimpan.', created) if created else self.env._('Kurs sudah yang terbaru.')
        if self.message:
            text = f'{text} {self.message}' if ok or created else self.message
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'message': text, 'type': 'success' if ok else 'warning', 'sticky': not ok, 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def action_fetch(self):
        self.ensure_one()
        self.check_access('write')
        return self._notify(self._fetch())

    def action_accept_held(self):
        self.ensure_one()
        self.check_access('write')
        created = self._fetch(accept_jump=True)
        if created:
            self.message_post(body=self.env._('Kurs yang ditahan diterima setelah diperiksa.'))
        return self._notify(created)

    def action_view_rates(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Riwayat Kurs'), 'res_model': 'res.currency.rate', 'view_mode': 'list',
            'views': [(self.env.ref('clickerp_currency_rate.view_rate_history_list').id, 'list')],
            'search_view_id': [self.env.ref('clickerp_currency_rate.view_rate_history_search').id],
            'domain': [*self._rate_domain(), ('currency_id', 'in', self._currencies().ids)],
        }

    @api.model
    def action_open_current(self):
        company = self.env.company.root_id
        self.check_access('read')
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kurs Otomatis'), 'res_model': self._name, 'view_mode': 'form',
                'res_id': self._ensure_feeds(company).id}
