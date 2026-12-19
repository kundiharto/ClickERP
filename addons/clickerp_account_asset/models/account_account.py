from odoo import fields, models


class AccountAccount(models.Model):
    _inherit = 'account.account'

    create_asset = fields.Selection([('no', 'Tidak'), ('draft', 'Buat dalam draf'), ('validate', 'Buat dan validasi')], 'Buat Aset', default='no', required=True,
                                    help='Saat tagihan vendor diposting, baris yang memakai akun ini otomatis menjadi aset.')
    asset_model_id = fields.Many2one('account.asset', 'Model Penyusutan', domain="[('state', '=', 'model')]")
    multiple_assets_per_line = fields.Boolean('Beberapa aset per baris', help='Buat satu aset per unit kuantitas pada baris tagihan.')
