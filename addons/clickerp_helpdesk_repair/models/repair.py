from odoo import api, fields, models
from odoo.exceptions import UserError

LOCKED = {'under_warranty', 'ticket_id', 'warranty_basis'}
OPEN = ('draft', 'confirmed')


class RepairOrder(models.Model):
    _inherit = 'repair.order'

    ticket_id = fields.Many2one('clickerp.helpdesk.ticket', 'Tiket Asal', readonly=True, copy=False, index='btree_not_null', ondelete='set null')
    ticket_label = fields.Char('Tiket', compute='_compute_ticket_label', compute_sudo=True, help='Nomor dan judul tiket; bagian Gudang tidak perlu hak ke Helpdesk untuk membacanya.')
    warranty_basis = fields.Char('Dasar Garansi', readonly=True, copy=False)

    @api.depends('ticket_id.code', 'ticket_id.name')
    def _compute_ticket_label(self):
        for repair in self:
            repair.ticket_label = f'{repair.ticket_id.code} · {repair.ticket_id.name}' if repair.ticket_id else False

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(vals.get('ticket_id') for vals in vals_list):
            raise UserError(self.env._('Perbaikan untuk tiket dibuat lewat tombol “Minta Perbaikan” di tiketnya.'))
        return super().create(vals_list)

    def write(self, vals):
        # Garansi menentukan apakah pelanggan ditagih, jadi asalnya harus tetap bisa dilacak ke pengiriman atau ke keputusan manajer.
        if not self.env.su and LOCKED & set(vals):
            for repair in self:
                if (vals.get('ticket_id', repair.ticket_id.id) != repair.ticket_id.id or
                        repair.ticket_id and (vals.get('under_warranty', repair.under_warranty) != repair.under_warranty or vals.get('warranty_basis', repair.warranty_basis) != repair.warranty_basis)):
                    raise UserError(self.env._('Garansi perbaikan %s mengikuti tiketnya. Minta Manajer Layanan mengubahnya dari tiket, dengan alasan.', repair.name))
        before = {repair: repair.state for repair in self} if 'state' in vals else {}
        result = super().write(vals)
        for repair, state in before.items():
            if repair.state != state and repair.state in ('done', 'cancel') and repair.sudo().ticket_id:
                repair.sudo().ticket_id._repair_closed(repair.sudo())
        return result
