"""Pengaturan langganan per perusahaan."""
from odoo import api, fields, models


class SubscriptionPolicy(models.Model):
    _name = 'clickerp.subscription.policy'
    _description = 'Pengaturan Langganan'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    remind = fields.Boolean('Ingatkan Sales', default=True, tracking=True, help='Kontrak yang masanya hampir berakhir muncul di Pekerjaan Saya milik salesnya. Tidak ada pesan ke pelanggan.')
    ahead_days = fields.Integer('Ingatkan Sebelum (hari)', default=60, tracking=True)
    term_months = fields.Integer('Masa Kontrak (bulan)', default=12, tracking=True,
                                 help='Untuk kontrak yang ditagih lebih sering dari ini, misalnya bulanan: masanya dihitung dari tanggal mulainya. Kontrak yang periode tagihannya sama atau lebih panjang mengikuti periode tagihannya.')

    _company_unique = models.Constraint('unique(company_id)', 'Pengaturan untuk perusahaan ini sudah ada.')
    _ranges = models.Constraint('CHECK(ahead_days BETWEEN 1 AND 365 AND term_months BETWEEN 1 AND 120)', 'Pengingat harus 1–365 hari, dan masa kontrak 1–120 bulan.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Pengaturan Langganan')

    @api.model
    def _for(self, company):
        policy = self.sudo().search([('company_id', '=', company.id)], limit=1)
        return policy or self.sudo().create({'company_id': company.id})

    @api.model
    def _term_months(self, company):
        """Tanpa membuat pengaturannya, karena dipanggil saat field tersimpan dihitung."""
        return self.sudo().search([('company_id', '=', company.id)], limit=1).term_months or self._fields['term_months'].default(self)

    def write(self, vals):
        result = super().write(vals)
        if 'term_months' in vals:
            contracts = self.env['sale.order'].sudo().search([('company_id', 'in', self.company_id.ids), ('sub_term_end', '!=', False)])
            self.env.add_to_compute(contracts._fields['sub_term_end'], contracts)
        return result

    @api.model
    def _open(self):
        """Pengaturan perusahaan aktif langsung terbuka, tanpa daftar."""
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pengaturan Langganan'), 'res_model': self._name, 'res_id': self._for(self.env.company).id, 'view_mode': 'form', 'views': [(False, 'form')]}
