"""Rekap “Halaman yang Berujung Permintaan”.

Hanya jumlah per halaman. Pengunjung, peluang, dan pelanggannya tidak pernah ikut, karena pembacanya (pengelola situs) belum tentu berhak melihatnya.
Hitungannya memakai sudo sesudah hak membuka rekapnya diperiksa; nilai pesanan hanya dihitung untuk yang memang boleh melihat semua penjualan."""
from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command, Domain

REVENUE_GROUPS = ('sales_team.group_sale_salesman_all_leads', 'account.group_account_readonly')
MAX_ROWS = 500


class WebPageReport(models.TransientModel):
    _name = 'clickerp.web.page.report'
    _description = 'Halaman yang Berujung Permintaan'

    website_id = fields.Many2one('website', 'Situs', required=True, default=lambda self: self._default_website())
    date_from = fields.Date('Dari', required=True, default=lambda self: self._local_today() - timedelta(days=29))
    date_to = fields.Date('Sampai', required=True, default=lambda self: self._local_today())
    line_ids = fields.One2many('clickerp.web.page.line', 'report_id', 'Halaman', compute='_compute_lines', store=True)
    source_line_ids = fields.One2many('clickerp.web.source.line', 'report_id', 'Sumber', compute='_compute_lines', store=True)
    show_sales = fields.Boolean(compute='_compute_show')
    show_revenue = fields.Boolean(compute='_compute_show')
    show_presence = fields.Boolean(compute='_compute_show')
    currency_id = fields.Many2one('res.currency', compute='_compute_show')
    batch_id = fields.Many2one('clickerp.web.search.batch', compute='_compute_search')
    query_ids = fields.Many2many('clickerp.web.search.line', compute='_compute_search')
    mail_note = fields.Char(compute='_compute_notes')
    visitor_note = fields.Char(compute='_compute_notes')
    search_note = fields.Char(compute='_compute_notes')
    limit_note = fields.Char(compute='_compute_notes')

    @api.depends('website_id')
    def _compute_display_name(self):
        for report in self:
            report.display_name = self.env._('Halaman yang Berujung Permintaan')

    @api.model
    def _default_website(self):
        sites = self.env['website'].sudo().search([])
        return sites.filtered(lambda w: w.company_id == self.env.company)[:1] or sites[:1]

    @api.model
    def action_open(self):
        report = self.create({})
        return report._action()

    def _action(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Halaman yang Berujung Permintaan'), 'res_model': self._name, 'res_id': self.id, 'views': [[False, 'form']], 'target': 'main'}

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for report in self:
            if report.date_from > report.date_to:
                raise UserError(self.env._('Tanggal “Dari” harus sebelum tanggal “Sampai”.'))

    def _compute_show(self):
        presence = self.env.ref('clickerp_pi_content.action_pi_presence_map', raise_if_not_found=False)
        for report in self:
            report.show_sales = self._has_orders()
            report.show_revenue = report.show_sales and any(self.env.user.has_group(group) for group in REVENUE_GROUPS)
            report.show_presence = bool(presence) and self.env.user.has_group('clickerp_pi_core.group_pi_user')
            report.currency_id = self.env.company.currency_id

    @api.model
    def _has_orders(self):
        return 'order_ids' in self.env['crm.lead']._fields   # milik sale_crm, yang tidak selalu terpasang

    # ------------------------------------------------------------------ menghitung
    def _zone(self):
        return ZoneInfo(self.env.user.tz or 'Asia/Jakarta')

    @api.model
    def _local_today(self):
        """Hari ini di zona yang sama dengan `_bounds`. Bawaannya memakai UTC untuk pengguna tanpa zona waktu, jadi permintaan sebelum pukul 07.00 WIB tidak ikut."""
        return datetime.now(self._zone()).date()

    def _bounds(self):
        """Awal hari pertama dan akhir hari terakhir di zona waktu pengguna, dalam UTC."""
        zone = self._zone()
        return tuple(datetime.combine(day, time.min, tzinfo=zone).astimezone(timezone.utc).replace(tzinfo=None) for day in (self.date_from, self.date_to + timedelta(days=1)))

    def _leads(self):
        """Permintaan dari situs: yang halamannya tercatat, atau yang tertaut ke pengunjung (cara Odoo menandai formulir situs)."""
        start, end = self._bounds()
        site = self.website_id.id
        return self.env['crm.lead'].sudo().with_context(active_test=False).search(
            Domain([('create_date', '>=', start), ('create_date', '<', end), ('company_id', 'in', [False, *self.env.companies.ids])])
            & (Domain('web_form_website_id', '=', site) | (Domain('web_form_website_id', '=', False) & Domain('visitor_ids.website_id', '=', site))))

    def _count_visitors(self, rows):
        start, end = self._bounds()
        seen = defaultdict(set)
        for url, visitors in self.env['website.track'].sudo()._read_group(
                [('visit_datetime', '>=', start), ('visit_datetime', '<', end), ('url', '!=', False), ('visitor_id.website_id', '=', self.website_id.id)], ['url'], ['visitor_id:array_agg_distinct']):
            seen[self.website_id._page_path(url)].update(visitors)
        for path, visitors in seen.items():
            rows[path]['visitor_count'] = len(visitors)

    def _count_viewed(self, rows, leads):
        """Halaman yang dibuka pengunjung yang sama sebelum mengirim permintaannya. Satu permintaan dihitung sekali per halaman."""
        if not leads:
            return
        self.env.flush_all()
        self.env.cr.execute("""
            SELECT DISTINCT l.id, t.url
              FROM crm_lead l
              JOIN crm_lead_website_visitor_rel r ON r.crm_lead_id = l.id
              JOIN website_track t ON t.visitor_id = r.website_visitor_id AND t.visit_datetime <= l.create_date
             WHERE l.id IN %s AND t.url IS NOT NULL""", [tuple(leads.ids)])
        viewed = defaultdict(set)
        for lead, url in self.env.cr.fetchall():
            viewed[self.website_id._page_path(url)].add(lead)
        for path, found in viewed.items():
            rows[path]['viewed_count'] = len(found)

    def _orders_by_lead(self, leads):
        """{peluang: (penawaran, pesanan, nilai pesanan)}; penawaran batal tidak dihitung."""
        found = defaultdict(lambda: [0, 0, 0.0])
        if not leads or not self._has_orders():
            return found
        currency = self.env.company.currency_id
        for order in self.env['sale.order'].sudo().search([('opportunity_id', 'in', leads.ids), ('state', '!=', 'cancel'), ('company_id', 'in', self.env.companies.ids)]):
            numbers = found[order.opportunity_id.id]
            numbers[0] += 1
            if order.state not in ('draft', 'sent'):
                numbers[1] += 1
                if self.show_revenue:
                    numbers[2] += order.currency_id._convert(order.amount_untaxed, currency, order.company_id, order.date_order or fields.Date.context_today(self))
        return found

    @api.depends('website_id', 'date_from', 'date_to')
    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_lines(self):
        for report in self:
            pages, sources = report._rows() if report.website_id and report.date_from and report.date_to and report.date_from <= report.date_to else ([], [])
            report.line_ids = [Command.clear(), *(Command.create(row) for row in pages)]
            report.source_line_ids = [Command.clear(), *(Command.create(row) for row in sources)]

    def _rows(self):
        self.ensure_one()
        _ = self.env._
        rows, sources = defaultdict(lambda: defaultdict(int)), defaultdict(lambda: defaultdict(int))
        self._count_visitors(rows)
        leads = self._leads()
        orders = self._orders_by_lead(leads)
        for lead in leads:
            path = lead.web_form_path or False
            for row in (rows[path], sources[lead.source_id.name or _('Tanpa sumber'), path]):
                row['lead_count'] += 1
                for name, value in zip(('quote_count', 'order_count', 'revenue'), orders[lead.id]):
                    row[name] += value
        self._count_viewed(rows, leads)
        for path, name in self.website_id._pages_sending_mail().items():
            rows[path]['sends_email'] = True
        for stat in self._latest_batch('page').line_ids:
            rows[stat.name].update(clicks=stat.clicks, impressions=stat.impressions, position=stat.position)
        names = {self.website_id._page_path(page.url): page.name for page in self.env['website.page'].sudo().search(self.website_id.website_domain())}

        def label(path):
            return names.get(path) or path if path else _('Halaman tidak diketahui')

        ranked = sorted(rows.items(), key=lambda kv: (not kv[1]['sends_email'], not kv[0], -kv[1]['lead_count'], -kv[1]['viewed_count'], -kv[1]['visitor_count'], -kv[1]['clicks'], kv[0] or ''))
        by_source = sorted(sources.items(), key=lambda kv: (-kv[1]['lead_count'], kv[0][0], kv[0][1] or ''))
        return ([{**row, 'sequence': i, 'path': path, 'name': label(path)} for i, (path, row) in enumerate(ranked[:MAX_ROWS])],
                [{**row, 'sequence': i, 'source': source, 'path': path, 'name': label(path)} for i, ((source, path), row) in enumerate(by_source[:MAX_ROWS])])

    # ------------------------------------------------------------------ Search Console
    def _latest_batch(self, kind):
        """Satu berkas saja: rentangnya boleh saling menindih, jadi angkanya tidak boleh dijumlahkan."""
        return self.env['clickerp.web.search.batch'].sudo().search([
            ('website_id', '=', self.website_id.id), ('kind', '=', kind), ('page_path', '=', False), ('date_from', '<=', self.date_to), ('date_to', '>=', self.date_from)], order='date_to desc, id desc', limit=1)

    @api.depends('website_id', 'date_from', 'date_to')
    def _compute_search(self):
        Batch = self.env['clickerp.web.search.batch'].sudo()
        for report in self:
            report.batch_id = report.query_ids = False
            if not (report.website_id and report.date_from and report.date_to):
                continue
            report.batch_id = report._latest_batch('page')
            batches = report._latest_batch('query')
            per_page = Batch.search([('website_id', '=', report.website_id.id), ('kind', '=', 'query'), ('page_path', '!=', False), ('date_from', '<=', report.date_to), ('date_to', '>=', report.date_from)],
                                    order='date_to desc, id desc')
            for found in per_page.grouped('page_path').values():
                batches |= found[0]
            report.query_ids = batches.line_ids.sorted(lambda q: (-q.clicks, -q.impressions, q.name))

    # ------------------------------------------------------------------ catatan di atas tabel
    @api.depends('line_ids', 'batch_id')
    def _compute_notes(self):
        _ = self.env._
        days = self.env['ir.config_parameter'].sudo().get_int('website.visitor.live.days') or 60
        for report in self:
            mailing = report.line_ids.filtered('sends_email').mapped('path')
            report.mail_note = bool(mailing) and _('Formulir di %s masih mengirim email, jadi permintaannya tidak tercatat di CRM dan tidak terhitung di sini.', ', '.join(mailing))
            old = report.date_from and report.date_from < fields.Date.context_today(self) - timedelta(days=days)
            report.visitor_note = bool(old) and _('Kunjungan yang tidak berujung permintaan dihapus Odoo setelah %s hari, jadi jumlah pengunjung di awal rentang ini lebih kecil dari sebenarnya.', days)
            batch = report.batch_id
            report.search_note = bool(batch) and _('Klik, tayangan, dan posisi dari berkas Search Console %(a)s sampai %(b)s.', a=batch.date_from.strftime('%d/%m/%Y'), b=batch.date_to.strftime('%d/%m/%Y'))
            report.limit_note = len(report.line_ids) >= MAX_ROWS and _('Hanya %s halaman teratas yang ditampilkan.', MAX_ROWS)

    # ------------------------------------------------------------------ tombol
    def action_import(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Impor dari Search Console'), 'res_model': 'clickerp.web.search.import', 'views': [[False, 'form']], 'target': 'new',
                'context': {'default_website_id': self.website_id.id}}

    def action_presence(self):
        return self.env['ir.actions.actions']._for_xml_id('clickerp_pi_content.action_pi_presence_map')


class WebPageLine(models.TransientModel):
    _name = 'clickerp.web.page.line'
    _description = 'Baris Halaman'
    _order = 'sequence, id'

    report_id = fields.Many2one('clickerp.web.page.report', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer()
    path = fields.Char('Alamat', readonly=True)
    name = fields.Char('Halaman', readonly=True)
    visitor_count = fields.Integer('Pengunjung', readonly=True, help='Pengunjung berbeda yang membuka halaman ini dalam rentang tanggalnya. Halaman yang pelacakannya mati selalu nol.')
    lead_count = fields.Integer('Permintaan dari Formulirnya', readonly=True, help='Permintaan yang formulirnya dikirim dari halaman ini.')
    viewed_count = fields.Integer('Dilihat Sebelum Meminta', readonly=True,
                                  help='Permintaan yang pengirimnya sempat membuka halaman ini lebih dulu. Satu permintaan bisa muncul di banyak halaman, jadi jangan dijumlahkan.')
    quote_count = fields.Integer('Penawaran', readonly=True, help='Penawaran dari permintaan di kolom Permintaan dari Formulirnya, termasuk yang sudah menjadi pesanan. Yang batal tidak dihitung.')
    order_count = fields.Integer('Pesanan', readonly=True, help='Penawaran yang sudah dikonfirmasi.')
    revenue = fields.Monetary('Nilai Pesanan', readonly=True, help='Sebelum pajak.')
    currency_id = fields.Many2one(related='report_id.currency_id')
    clicks = fields.Integer('Klik Google', readonly=True)
    impressions = fields.Integer('Tayangan Google', readonly=True)
    position = fields.Float('Posisi Google', digits=(6, 1), readonly=True, help='Urutan rata-rata di hasil pencarian; makin kecil makin baik.')
    sends_email = fields.Boolean('Mengirim Email', readonly=True, help='Formulir di halaman ini mengirim email, bukan membuat peluang di CRM.')

    def action_open_page(self):
        self.ensure_one()
        if not self.path:
            raise UserError(self.env._('Halaman permintaan ini tidak diketahui.'))
        site = self.report_id.website_id.sudo()
        return {'type': 'ir.actions.act_url', 'url': f"{(site.domain or '').rstrip('/')}{self.path}", 'target': 'new'}


class WebSourceLine(models.TransientModel):
    _name = 'clickerp.web.source.line'
    _description = 'Baris Sumber'
    _order = 'sequence, id'

    report_id = fields.Many2one('clickerp.web.page.report', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer()
    source = fields.Char('Sumber', readonly=True)
    path = fields.Char('Alamat', readonly=True)
    name = fields.Char('Halaman', readonly=True)
    lead_count = fields.Integer('Permintaan', readonly=True)
    quote_count = fields.Integer('Penawaran', readonly=True)
    order_count = fields.Integer('Pesanan', readonly=True)
    revenue = fields.Monetary('Nilai Pesanan', readonly=True)
    currency_id = fields.Many2one(related='report_id.currency_id')
