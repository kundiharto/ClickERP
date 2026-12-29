from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.control import APPROVER
from ..models.transfer import REASONS


class OwnerWizard(models.TransientModel):
    _name = 'clickerp.customer.owner.wizard'
    _description = 'Ganti PJ'

    partner_ids = fields.Many2many('res.partner', string='Pelanggan', required=True)
    new_owner_id = fields.Many2one('res.users', 'PJ Baru', required=True, domain="[('share', '=', False)]")
    reason_code = fields.Selection(REASONS, 'Sebab', required=True)
    reason_note = fields.Text('Penjelasan', required=True)
    refuse_old = fields.Boolean('Pelanggan tidak ingin dihubungi PJ lama')
    move_open = fields.Boolean('Peluang, Inquiry, dan penawaran terbuka ikut pindah', default=True)
    result_note = fields.Char(compute='_compute_result_note')

    @api.depends('partner_ids', 'new_owner_id')
    def _compute_result_note(self):
        for rec in self:
            judge = self.env.user.has_group(APPROVER) and rec.new_owner_id != self.env.user
            asked = rec.partner_ids.filtered(lambda p: p._origin and p._origin.sudo().user_id and p._origin._owner_needs_decision() and not (judge and p.sudo().user_id != self.env.user))
            rec.result_note = self.env._('Pengajuannya dikirim ke penyetuju. PJ-nya belum berganti sampai disetujui.') if asked else self.env._('PJ-nya langsung berganti dan tercatat atas nama Anda.')

    def action_confirm(self):
        self.ensure_one()
        if len(self.partner_ids) > 20 and not self.env.user.has_group(APPROVER):
            raise UserError(self.env._('Paling banyak 20 pelanggan sekali mengajukan.'))
        if len(self.partner_ids) > 200:
            raise UserError(self.env._('Paling banyak 200 pelanggan sekali ganti. Untuk mempertahankan PJ sementara, pakai “Pertahankan PJ” yang tanpa batas.'))
        made = self.env['clickerp.customer.transfer']._start(self.partner_ids, self.new_owner_id, self.reason_code, self.reason_note, self.refuse_old and self.reason_code == 'customer', self.move_open)
        waiting = made.filtered(lambda t: t.state == 'pending')
        text = self.env._('%s pengajuan dikirim ke penyetuju.', len(waiting)) if waiting else self.env._('PJ %s pelanggan sudah berganti.', len(made))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'success', 'message': text, 'next': {'type': 'ir.actions.act_window_close'}}}
