"""Pengaturan kalibrasi ulang per perusahaan."""
from odoo import api, fields, models

SEQUENCE = 'clickerp.calibration.result'


class RecalPolicy(models.Model):
    _name = 'clickerp.recal.policy'
    _description = 'Pengaturan Kalibrasi Ulang'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    remind = fields.Boolean('Ingatkan Sales', default=True, tracking=True, help='Bila dimatikan, daftarnya tetap terisi tetapi tidak muncul di Pekerjaan Saya dan Insights.')
    ahead_days = fields.Integer('Ingatkan Sebelum (hari)', default=60, tracking=True)
    history_months = fields.Integer('Riwayat Pengiriman (bulan)', default=24, tracking=True, help='Barang yang dikirim lebih lama dari ini tidak dimasukkan sendiri ke daftar.')
    service_product_id = fields.Many2one('product.product', 'Jasa Kalibrasi Bawaan', domain="[('type', '=', 'service'), ('sale_ok', '=', True)]", tracking=True,
                                         help='Dipakai saat penawaran kalibrasi dibuat. Bisa diganti di penawarannya.')
    self_issue = fields.Boolean('Pembuat Boleh Menerbitkan Sendiri', tracking=True, help='Bila dimatikan, hasil kalibrasi diterbitkan oleh orang lain, bukan yang mengukurnya.')
    accreditation = fields.Char('Nomor Akreditasi', tracking=True, help='Tercetak di laporan. Selama kosong, laporannya menyebut bahwa dokumen itu bukan sertifikat laboratorium terakreditasi.')
    sequence_id = fields.Many2one('ir.sequence', 'Nomor Hasil Kalibrasi', readonly=True, copy=False)
    unit_count = fields.Integer('Alat Terdaftar', compute='_compute_counts')
    category_count = fields.Integer('Kategori yang Diatur', compute='_compute_counts')

    _company_unique = models.Constraint('unique(company_id)', 'Pengaturan untuk perusahaan ini sudah ada.')
    _ranges = models.Constraint('CHECK(ahead_days BETWEEN 1 AND 365 AND history_months BETWEEN 1 AND 120)', 'Pengingat harus 1–365 hari, dan riwayat pengiriman 1–120 bulan.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Kalibrasi Ulang')

    def _compute_counts(self):
        categories = self.env['product.category'].sudo().search_count([('recal_months', '>', 0)])
        for rec in self:
            rec.unit_count = self.env['clickerp.customer.unit'].sudo().search_count([('company_id', '=', rec.company_id.id)])
            rec.category_count = categories

    @api.model
    def _for(self, company):
        policy = self.sudo().search([('company_id', '=', company.id)], limit=1)
        return policy or self.sudo().create({'company_id': company.id})

    @api.model_create_multi
    def create(self, vals_list):
        policies = super().create(vals_list)
        for rec in policies:
            services = self.env['product.product'].sudo().search([('type', '=', 'service'), ('sale_ok', '=', True), ('name', 'ilike', 'kalibrasi'), ('company_id', 'in', (False, rec.company_id.id))], limit=2)
            if not rec.service_product_id and len(services) == 1:      # lebih dari satu tidak ditebak
                rec.service_product_id = services
            rec.sudo().sequence_id = self.env['ir.sequence'].sudo().create({'name': f'Hasil Kalibrasi {rec.company_id.name}', 'code': SEQUENCE, 'prefix': 'KAL/%(range_year)s/', 'padding': 4,
                                                                            'use_date_range': True, 'implementation': 'no_gap', 'company_id': rec.company_id.id})
        return policies

    @api.model
    def _open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kalibrasi Ulang'), 'res_model': self._name, 'res_id': self._for(self.env.company).id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def action_open_categories(self):
        """Hanya kategori yang berisi barang beserta induknya; daftar kategori lengkap biasanya jauh lebih panjang."""
        used = set()
        for category, _count in self.env['product.template'].sudo()._read_group([('type', '!=', 'service'), ('sale_ok', '=', True)], ['categ_id'], ['__count']):
            used.update(int(part) for part in (category.parent_path or '').split('/') if part)
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_customer_calibration.action_recal_categories'), 'domain': [('id', 'in', sorted(used))]}

    def action_fetch(self):
        """Pengiriman lama dan baru langsung dibaca, tanpa menunggu pekerjaan malam."""
        self.ensure_one()
        self.check_access('write')
        count = self.env['clickerp.customer.unit']._sync_deliveries(self.company_id)
        if count:
            kind, text = 'success', self.env._('%s baris alat ditambahkan dari pengiriman.', count)
        elif not self.category_count:
            kind, text = 'warning', self.env._('Belum ada kategori yang punya jarak kalibrasi. Klik Atur Kategori dulu.')
        else:
            kind, text = 'info', self.env._('Daftarnya sudah sesuai dengan pengiriman.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': kind, 'message': text, 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}
