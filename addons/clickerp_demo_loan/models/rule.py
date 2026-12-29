from odoo import api, fields, models


class DemoRule(models.Model):
    _name = 'clickerp.demo.rule'
    _description = 'Aturan Pinjaman Demo'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    days = fields.Integer('Lama Pinjam Bawaan (hari)', default=14, required=True, tracking=True)
    max_days = fields.Integer('Paling Lama Tanpa Manajer (hari)', default=30, required=True, tracking=True, help='Lebih lama dari ini, atau diperpanjang melewatinya, hanya oleh Manajer Penjualan. 0 berarti tanpa batas.')
    remind_days = fields.Integer('Ingatkan Sebelum Kembali (hari)', default=2, required=True, tracking=True)
    source_id = fields.Many2one('stock.location', 'Diambil dari', domain="[('usage', '=', 'internal'), ('company_id', 'in', (False, company_id))]", tracking=True, help='Lokasi unit demo. Kosong berarti stok gudang utama.')
    location_id = fields.Many2one('stock.location', 'Lokasi Unit Dipinjam', readonly=True, help='Unit di sini tetap milik perusahaan, tetapi tidak bisa dijanjikan ke pelanggan lain.')

    _company_unique = models.Constraint('unique(company_id)', 'Aturan pinjaman perusahaan ini sudah ada.')
    _ranges = models.Constraint('CHECK(days BETWEEN 1 AND 365 AND max_days >= 0 AND remind_days BETWEEN 0 AND 60)', 'Periksa lagi jumlah harinya.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Aturan Pinjaman Demo')

    @api.model
    def _for(self, company):
        rule = self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().create({'company_id': company.id})
        if not rule.location_id:
            rule.location_id = self.env['stock.location'].sudo().create({'name': self.env._('Dipinjam Pelanggan'), 'usage': 'internal', 'company_id': company.id, 'sale_ready': False})
        return rule

    @api.model
    def _open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aturan Pinjaman Demo'), 'res_model': self._name, 'res_id': self._for(self.env.company).id, 'views': [(False, 'form')]}
