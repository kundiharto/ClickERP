from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    match_policy = fields.Selection([('flag', 'Hanya menandai'), ('hold', 'Menahan pembayaran')], 'Bila tagihan tidak cocok', default='flag', required=True)
    match_hold_no_order = fields.Boolean('Tahan juga tagihan tanpa order')
    match_qty_tolerance = fields.Float('Toleransi Jumlah (%)', digits=(5, 2))
    match_price_tolerance = fields.Float('Toleransi Harga (%)', digits=(5, 2))

    @api.constrains('match_qty_tolerance', 'match_price_tolerance')
    def _check_match_tolerance(self):
        for company in self:
            if not (0 <= company.match_qty_tolerance <= 100 and 0 <= company.match_price_tolerance <= 100):
                raise ValidationError(self.env._('Isi toleransi pencocokan tagihan antara 0 dan 100 persen.'))


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    match_policy = fields.Selection(
        related='company_id.match_policy', readonly=False, required=True,
        help='Hanya menandai: tagihan diberi status, pembayaran tetap bisa dibuat. '
             'Menahan pembayaran: tagihan yang tidak cocok tidak bisa dibayar sampai dikoreksi atau pengecualiannya disetujui.')
    match_hold_no_order = fields.Boolean(
        related='company_id.match_hold_no_order', readonly=False,
        help='Tagihan yang tidak tertaut ke order pembelian (misalnya listrik atau sewa) ikut ditahan.')
    match_qty_tolerance = fields.Float(
        related='company_id.match_qty_tolerance', readonly=False,
        help='Kelebihan jumlah yang masih dianggap cocok, dalam persen dari barang yang diterima. 0 = harus sama persis.')
    match_price_tolerance = fields.Float(
        related='company_id.match_price_tolerance', readonly=False,
        help='Selisih harga, naik atau turun, yang masih dianggap cocok, dalam persen dari harga order. 0 = harus sama persis.')
