"""Aturan sewa tiap perusahaan. Tidak ada angka kebijakan yang ditanam di kode lain."""
from odoo import api, fields, models


class RentalRule(models.Model):
    _name = 'clickerp.rental.rule'
    _description = 'Aturan Sewa'
    _inherit = ['mail.thread']
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda self: self.env.company, ondelete='cascade')
    count_mode = fields.Selection([('inclusive', 'Tanggal keluar dan tanggal kembali sama-sama dihitung'), ('nights', 'Selisih harinya saja')], 'Cara Menghitung Hari',
                                  required=True, default='inclusive', tracking=True, help='Keluar tanggal 1 dan kembali tanggal 5: cara pertama 5 hari, cara kedua 4 hari.')
    gap_days = fields.Integer('Jeda Antar Sewa (hari)', default=0, tracking=True, help='Waktu untuk memeriksa dan membersihkan alat. 0 = boleh keluar lagi sehari sesudah kembali.')
    late_percent = fields.Float('Biaya per Hari Terlambat (%)', default=100, tracking=True, help='Bagian dari tarif harian. 100 = sama dengan tarif harian, 0 = tidak pernah diusulkan.')
    late_grace = fields.Integer('Kelonggaran (hari)', default=0, tracking=True, help='Hari terlambat yang tidak dihitung.')
    remind_days = fields.Integer('Ingatkan Sebelum Kembali (hari)', default=1, tracking=True)
    photo_required = fields.Boolean('Wajib Foto', default=True, tracking=True, help='Saat alat diserahkan dan saat kembali.')
    deposit_hold = fields.Boolean('Tahan Sebelum Deposit Masuk', tracking=True, help='Menyala: alat tidak bisa diserahkan sebelum Keuangan mencatat depositnya. Mati: hanya diperingatkan.')
    handler_id = fields.Many2one('res.users', 'Penyiap Alat', tracking=True, domain="[('share', '=', False), ('company_ids', 'in', company_id)]",
                                 help='Mendapat kegiatan “Siapkan alat” setiap ada sewa yang dikonfirmasi. Kosong = tidak ada kegiatan; gudang melihat daftarnya sendiri.')

    _company_unique = models.Constraint('unique(company_id)', 'Perusahaan ini sudah punya aturan sewa.')
    _numbers = models.Constraint('CHECK (gap_days >= 0 AND late_percent >= 0 AND late_grace >= 0 AND remind_days >= 0)', 'Angka aturan sewa tidak boleh negatif.')

    @api.depends('company_id')
    def _compute_display_name(self):
        for rule in self:
            rule.display_name = self.env._('Aturan Sewa %s', rule.company_id.name or '')

    @api.model
    def _ensure(self, companies):
        missing = companies - self.sudo().search([('company_id', 'in', companies.ids)]).company_id
        return self.sudo().create([{'company_id': company.id} for company in missing])

    @api.model
    def _for(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().new({'company_id': company.id})

    @api.model
    def action_open_current(self):
        self._ensure(self.env.company)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aturan Sewa'), 'res_model': self._name, 'res_id': self._for(self.env.company).id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def _days(self, start, end):
        self.ensure_one()
        return (end - start).days + 1 if self.count_mode == 'inclusive' else max((end - start).days, 1)


class ResCompany(models.Model):
    _inherit = 'res.company'

    @api.model_create_multi
    def create(self, vals_list):
        companies = super().create(vals_list)
        self.env['clickerp.rental.rule']._ensure(companies)
        return companies
