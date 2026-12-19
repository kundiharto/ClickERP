from odoo import fields, models
from odoo.exceptions import UserError


class AccountAssetSell(models.TransientModel):
    _name = 'account.asset.sell'
    _description = 'Jual / lepas aset'

    asset_id = fields.Many2one('account.asset', 'Aset', required=True, readonly=True)
    action = fields.Selection([('sell', 'Jual'), ('dispose', 'Lepas')], 'Tindakan', default='sell', required=True)
    date = fields.Date('Tanggal', required=True, default=fields.Date.context_today)
    invoice_id = fields.Many2one('account.move', 'Faktur Pelanggan', domain="[('move_type', '=', 'out_invoice'), ('state', '=', 'posted')]")
    invoice_line_id = fields.Many2one('account.move.line', 'Baris Faktur', domain="[('move_id', '=', invoice_id), ('display_type', '=', 'product')]")
    gain_account_id = fields.Many2one('account.account', 'Akun Keuntungan', domain="[('account_type', 'in', ('income', 'income_other'))]")
    loss_account_id = fields.Many2one('account.account', 'Akun Kerugian', domain="[('account_type', 'in', ('expense', 'expense_other'))]")
    note = fields.Text('Catatan')

    def action_confirm(self):
        self.ensure_one()
        if self.action == 'sell' and not self.invoice_line_id:
            raise UserError('Pilih faktur pelanggan dan baris faktur penjualannya.')
        self.asset_id._dispose(self.date, self.invoice_line_id if self.action == 'sell' else None, self.gain_account_id, self.loss_account_id)
        return {'type': 'ir.actions.act_window_close'}


class AccountAssetModify(models.TransientModel):
    _name = 'account.asset.modify'
    _description = 'Ubah penyusutan aset'

    asset_id = fields.Many2one('account.asset', 'Aset', required=True, readonly=True)
    date = fields.Date('Tanggal', required=True, default=fields.Date.context_today)
    method_number = fields.Integer('Durasi (periode tersisa)', required=True)
    salvage_value = fields.Monetary('Nilai yang Tidak Dapat Disusutkan', currency_field='currency_id')
    currency_id = fields.Many2one(related='asset_id.currency_id')
    note = fields.Text('Catatan')

    def action_modify(self):
        self.ensure_one()
        if self.method_number < 1:
            raise UserError('Durasi harus minimal 1 periode.')
        self.asset_id._modify(self.date, self.method_number, self.salvage_value)
        return {'type': 'ir.actions.act_window_close'}
