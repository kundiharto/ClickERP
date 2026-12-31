"""Aturan garansi per perusahaan."""
from odoo import api, fields, models

MANAGER = 'clickerp_helpdesk.group_helpdesk_manager'


class WarrantyPolicy(models.Model):
    _name = 'clickerp.warranty.policy'
    _description = 'Aturan Garansi'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    track = fields.Selection([('all', 'Semua barang bergaransi'), ('serial', 'Hanya yang bernomor seri'), ('off', 'Tidak dicatat')], 'Yang Didaftarkan', default='all', required=True, tracking=True,
                             help='Diisi sendiri setiap malam dari pengiriman yang masa garansinya tertulis di pesanan atau di produk.')
    history_months = fields.Integer('Riwayat Pengiriman (bulan)', default=24, required=True, tracking=True)
    remind = fields.Boolean('Ingatkan Sales Sebelum Garansi Habis', default=True, tracking=True)
    ahead_days = fields.Integer('Ingatkan Sebelum (hari)', default=30, required=True, tracking=True)
    remind_min = fields.Monetary('Hanya Barang Seharga Mulai', tracking=True, help='Harga satuan saat dijual. 0 berarti semua barang bergaransi diingatkan.')
    currency_id = fields.Many2one(related='company_id.currency_id')
    extension_product_id = fields.Many2one('product.product', 'Jasa Perpanjangan Bawaan', domain="[('type', '=', 'service'), ('sale_ok', '=', True)]", tracking=True,
                                           help='Dipakai saat perpanjangan ditawarkan. Lamanya diisi di produknya, atau di isian di bawah ini.')
    extension_months = fields.Integer('Lama Perpanjangan (bulan)', default=12, required=True, tracking=True, help='Dipakai bila produknya tidak menyebut lamanya sendiri.')
    manual_rule = fields.Selection([('manager', 'Diputuskan Manajer Layanan'), ('free', 'Langsung berlaku')], 'Garansi yang Diketik Sendiri', default='manager', required=True, tracking=True,
                                   help='Bila tanggal atau masa garansi di tiket berbeda dari data pengirimannya. Sebelum diputuskan, perbaikannya tercatat berbayar.')
    repair_rule = fields.Selection([('manager', 'Hanya manajer'), ('free', 'Siapa pun yang membuat perbaikan')], 'Garansi Perbaikan Tanpa Tiket', default='manager', required=True, tracking=True,
                                   help='Siapa yang boleh menandai perbaikan barang pelanggan sebagai garansi bila tidak ada tiketnya.')
    agent_expense = fields.Boolean('Agen Mencatat Ongkos yang Ia Bayar', default=True, tracking=True,
                                   help='Misalnya ongkos kirim. Agen hanya melihat ongkos yang ia catat sendiri, tanpa harga pokok dan laporan Biaya Garansi. '
                                        'Bila dimatikan, hanya yang berhak melihat harga pokok yang mencatatnya.')
    replace_rule = fields.Selection([('rest', 'Sisa garansi unit lama'), ('new', 'Garansi baru')], 'Garansi Unit Pengganti', default='rest', required=True, tracking=True)

    covered_text = fields.Text('Yang Ditanggung', tracking=True, help='Satu hal per baris. Berlaku untuk semua barang yang tidak punya ketentuan sendiri.')
    excluded_text = fields.Text('Yang Tidak Ditanggung', tracking=True, help='Satu hal per baris, misalnya: kerusakan karena salah pakai.')
    term_ids = fields.One2many('clickerp.warranty.term', 'policy_id', 'Ketentuan Khusus')
    quote_terms = fields.Selection([('none', 'Tidak dicetak'), ('short', 'Ringkas'), ('full', 'Lengkap')], 'Ketentuan di Penawaran', default='none', required=True, tracking=True,
                                   help='Ringkas hanya mencetak yang tidak ditanggung, dalam satu kalimat. Lengkap mencetak semuanya. Hanya untuk barang yang bergaransi, dan tidak berubah lagi setelah penawarannya dikirim.')
    repeat_count = fields.Integer('Kerusakan Berulang Sejak (klaim)', default=2, required=True, tracking=True, help='Alat ditandai bila klaimnya sebanyak ini dalam masa di bawahnya. 0 berarti tidak ditandai.')
    repeat_months = fields.Integer('Dalam (bulan)', default=12, required=True, tracking=True)
    portal = fields.Boolean('Garansi Tampil di Portal Pelanggan', tracking=True,
                            help='Pelanggan melihat alat, sisa garansi, dan kemajuan perbaikannya sendiri, serta bisa mengajukan keluhan dari sana. '
                                 'Periksa dulu isi Kartu Garansi sebelum dinyalakan, karena tanggalnya akan dibaca pelanggan.')

    _company_unique = models.Constraint('unique(company_id)', 'Aturan garansi perusahaan ini sudah ada.')
    _ranges = models.Constraint('CHECK(history_months BETWEEN 1 AND 240 AND ahead_days BETWEEN 1 AND 365 AND extension_months BETWEEN 1 AND 120 AND remind_min >= 0)', 'Periksa lagi angkanya.')

    _repeat = models.Constraint('CHECK((repeat_count = 0 OR repeat_count BETWEEN 2 AND 50) AND repeat_months BETWEEN 1 AND 120)', 'Kerusakan berulang dihitung mulai 2 klaim, dalam 1 sampai 120 bulan. Isi 0 bila tidak ingin ditandai.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Aturan Garansi')

    @api.model
    def _for(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().create({'company_id': company.id})

    @api.model
    def _open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aturan Garansi'), 'res_model': self._name, 'res_id': self._for(self.env.company).id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def action_fetch(self):
        self.ensure_one()
        self.check_access('write')
        count = self.env['clickerp.customer.unit']._sync_deliveries(self.company_id)
        text = self.env._('%s baris barang ditambahkan dari pengiriman.', count) if count else self.env._('Daftarnya sudah sesuai dengan pengiriman.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'success', 'message': text}}
