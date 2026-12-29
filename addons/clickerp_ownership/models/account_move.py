from odoo import api, fields, models
from odoo.exceptions import AccessError


class AccountMove(models.Model):
    _inherit = 'account.move'

    sold_by_user_id = fields.Many2one('res.users', 'Penjual Asal', readonly=True, copy=False, index='btree_not_null', ondelete='set null',
                                      help='Terisi sendiri saat fakturnya dialihkan karena penjualnya keluar kerja. Sales di faktur menagihnya, sedangkan omzet dan komisinya tetap milik penjual asal.')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            vals_list = [{k: v for k, v in vals.items() if k != 'sold_by_user_id'} for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        if 'sold_by_user_id' in vals and not self.env.su:
            raise AccessError(self.env._('Penjual asal diisi sistem saat fakturnya dialihkan.'))
        res = super().write(vals)
        if 'invoice_user_id' in vals:       # dikembalikan ke penjualnya sendiri
            self.sudo().filtered(lambda m: m.sold_by_user_id and m.sold_by_user_id == m.invoice_user_id).sold_by_user_id = False
        return res

    def _reverse_moves(self, default_values_list=None, cancel=False):
        reverses = super()._reverse_moves(default_values_list, cancel)
        for reverse in reverses.sudo().filtered(lambda m: m.reversed_entry_id.sold_by_user_id):
            reverse.sold_by_user_id = reverse.reversed_entry_id.sold_by_user_id      # nota kreditnya mengurangi penjual yang sama
        return reverses

    def _keep_seller(self):
        """Dipanggil sebelum fakturnya dialihkan ke orang lain. Pengalihan kedua tidak mengganti penjual asalnya."""
        for move in self.sudo().filtered(lambda m: m.invoice_user_id and not m.sold_by_user_id):
            move.sold_by_user_id = move.invoice_user_id
