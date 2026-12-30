from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

MANAGER = 'purchase.group_purchase_manager'


class PurchaseLayout(models.Model):
    """Isi surat order pembelian yang sama untuk semua pembeli. Satu per perusahaan."""
    _name = 'clickerp.purchase.layout'
    _description = 'Format Order Pembelian'
    _inherit = ['mail.thread']
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    language = fields.Selection([('vendor', 'Mengikuti bahasa pemasok'), ('id', 'Indonesia'), ('en', 'Inggris')], 'Bahasa Surat', required=True, default='vendor', tracking=True,
                                help='“Mengikuti bahasa pemasok”: Indonesia untuk pemasok yang bahasanya Indonesia, selain itu Inggris.')
    conditions = fields.Text('Syarat Pembelian', tracking=True, help='Satu syarat per baris. Kosong berarti kotaknya tidak dicetak.')
    conditions_en = fields.Text('Syarat Pembelian (Inggris)', tracking=True, help='Dipakai di surat berbahasa Inggris. Kosong berarti memakai yang di atas.')
    invoice_note = fields.Text('Alamat dan Syarat Penagihan', help='Misalnya alamat kirim tagihan dan dokumen yang harus dilampirkan.')
    show_vendor_code = fields.Boolean('Cetak Kode Barang Pemasok', default=True, help='Kode dan nama barang menurut pemasoknya, bila terisi di data produk.')
    show_words = fields.Boolean('Cetak Terbilang', default=True, help='Hanya untuk order dalam rupiah dan surat berbahasa Indonesia, dan selama terbilang dinyalakan di Pengaturan ▸ Penagihan.')
    sign_buyer = fields.Boolean('Kolom Tanda Tangan Pembeli', default=True)
    sign_approver = fields.Boolean('Kolom Tanda Tangan Penyetuju', default=True)
    approver_name = fields.Char('Nama Penyetuju', help='Kosong berarti nama yang menyetujui order itu di aplikasi. Bila tidak ada, garisnya kosong.')
    sign_vendor = fields.Boolean('Kolom Konfirmasi Pemasok', default=True)

    _company_unique = models.Constraint('unique(company_id)', 'Perusahaan ini sudah punya Format Order Pembelian.')

    @api.depends('company_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Format Order Pembelian %s', rec.company_id.name or '')

    @api.model
    def _for(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().new({'company_id': company.id})

    @api.model
    def action_open_current(self):
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Manajer Pembelian yang dapat mengubah Format Order Pembelian.'))
        layout = self.search([('company_id', '=', self.env.company.id)], limit=1) or self.create({'company_id': self.env.company.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Format Order Pembelian'), 'res_model': self._name, 'res_id': layout.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def action_preview(self):
        self.ensure_one()
        order = self.env['purchase.order'].search([('company_id', '=', self.company_id.id), ('order_line', '!=', False)], order='id desc', limit=1)
        if not order:
            raise UserError(self.env._('Belum ada order pembelian untuk dijadikan contoh. Buat satu dulu, lalu klik “Lihat Contoh PDF” lagi.'))
        return self.env.ref('purchase.action_report_purchase_order').report_action(order)
