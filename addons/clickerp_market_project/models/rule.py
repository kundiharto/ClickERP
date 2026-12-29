from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    clickerp_market_open = fields.Boolean(readonly=True)       # dibaca aturan akses; diisi dari Aturan Proyek Pasar


class MarketRule(models.Model):
    _name = 'clickerp.market.rule'
    _description = 'Aturan Proyek Pasar'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    visibility = fields.Selection([('closed', 'Hanya anggota proyeknya'), ('name', 'Nama, tahap, dan pemegangnya'), ('open', 'Seluruh isinya')], 'Terlihat oleh Sales Lain', default='name', required=True, tracking=True)
    official_enough = fields.Boolean('Satu Rujukan Resmi Sudah Cukup', default=True, tracking=True, help='Misalnya nomor atau halaman pengumuman pengadaan yang bisa dibuka siapa pun.')
    commercial_needed = fields.Integer('Bukti Lain yang Dibutuhkan', default=2, required=True, tracking=True, help='Bila tidak ada rujukan resmi: catatan rapat, spesifikasi yang diminta, atau percakapan dengan pihak proyek.')
    finder_rule = fields.Selection([('first', 'Yang lebih dulu mencatat dan terverifikasi'), ('both', 'Boleh lebih dari satu orang')], 'Bila Dua Orang Mendaftarkan Proyek yang Sama', default='first', required=True, tracking=True)
    pj_change = fields.Selection([('approval', 'Perlu disetujui'), ('free', 'Bebas, cukup tercatat')], 'Mengganti PJ Proyek', default='approval', required=True, tracking=True)
    review_registered = fields.Integer('Terdaftar (hari)', default=30, required=True, tracking=True)
    review_active = fields.Integer('Layak dan Pengembangan (hari)', default=30, required=True, tracking=True)
    review_tender = fields.Integer('Pengadaan dan Pelaksanaan (hari)', default=45, required=True, tracking=True, help='Dipakai bila tonggak berikutnya belum diisi.')
    match_months = fields.Integer('Permintaan Lama yang Ikut Dicocokkan (bulan)', default=6, required=True, tracking=True, help='Saat proyek baru didaftarkan, permintaan yang masih terbuka selama ini ikut diperiksa.')
    dormant_days = fields.Integer('Menjadi Tidur Setelah (hari)', default=90, required=True, tracking=True, help='Tanpa bukti, tautan, atau perubahan tahap selama ini. Proyek tidur ditinjau, tidak dihapus.')

    _company_unique = models.Constraint('unique(company_id)', 'Aturan proyek pasar perusahaan ini sudah ada.')
    _ranges = models.Constraint('CHECK(commercial_needed BETWEEN 1 AND 10 AND review_registered > 0 AND review_active > 0 AND review_tender > 0 AND dormant_days > 0 AND match_months BETWEEN 0 AND 36)', 'Periksa lagi angkanya.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Aturan Proyek Pasar')

    def _sync_company(self):
        for rec in self.sudo():
            rec.company_id.clickerp_market_open = rec.visibility == 'open'

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._sync_company()
        return records

    def write(self, vals):
        res = super().write(vals)
        if 'visibility' in vals:
            self._sync_company()
        return res

    @api.model
    def _for(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().create({'company_id': company.id})

    @api.model
    def _open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aturan Proyek Pasar'), 'res_model': self._name, 'res_id': self._for(self.env.company).id, 'views': [(False, 'form')]}
