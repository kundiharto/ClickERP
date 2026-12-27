from odoo import api, fields, models
from odoo.exceptions import UserError

from .repair import OPEN

ACTIVITY = 'clickerp_helpdesk_repair.activity_repair_finished'
STATE = {'draft': 'Menunggu Gudang', 'confirmed': 'Sedang dikerjakan', 'done': 'Selesai', 'cancel': 'Dibatalkan'}


class HelpdeskTicket(models.Model):
    _inherit = 'clickerp.helpdesk.ticket'

    repair_ids = fields.One2many('repair.order', 'ticket_id', 'Perbaikan', groups='stock.group_stock_user')
    repair_summary = fields.Char('Perbaikan Alat', compute='_compute_repair', compute_sudo=True)
    repair_open = fields.Boolean(compute='_compute_repair', compute_sudo=True)
    repair_done = fields.Boolean(compute='_compute_repair', compute_sudo=True)

    @api.depends('repair_ids.state', 'repair_ids.under_warranty', 'repair_ids.name')
    def _compute_repair(self):
        for ticket in self:
            repairs = ticket.repair_ids.sorted('id')
            ticket.repair_summary = ', '.join(
                f'{r.name}: {STATE.get(r.state, r.state)}, {"ditanggung garansi" if r.under_warranty else "berbayar"}' for r in repairs) or False
            ticket.repair_open = any(r.state in OPEN for r in repairs)
            ticket.repair_done = bool(repairs) and repairs[-1].state == 'done'

    def _open_repair(self):
        """Perbaikan yang masih berjalan untuk barang di tiket ini."""
        self.ensure_one()
        lot = self.sudo().delivery_line_id.lot_id
        return self.sudo().repair_ids.filtered(lambda r: r.state in OPEN and r.product_id == self.sudo().product_id and (not lot or r.lot_id == lot))[:1]

    def _show_repair(self, repair):
        """Bagian Gudang dibawa ke perbaikannya; agen tanpa hak Gudang cukup diberi tahu nomornya."""
        if self.env['repair.order'].has_access('read'):
            return {'type': 'ir.actions.act_window', 'res_model': 'repair.order', 'res_id': repair.id, 'view_mode': 'form', 'views': [(False, 'form')]}
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'title': self.env._('Perbaikan %s', repair.name), 'message': self.env._('Sudah ada di daftar Gudang. Kabar selesainya muncul di tiket ini.'),
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def action_request_repair(self):
        self.ensure_one()
        self.check_access('write')
        if not self.product_id:
            raise UserError(self.env._('Isi nomor seri atau produknya dulu, supaya garansinya bisa dihitung.'))
        repair = self._open_repair()
        if repair:
            return self._show_repair(repair)
        wizard = self.env['clickerp.repair.request'].create({'ticket_id': self.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Minta Perbaikan'), 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def action_open_repairs(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Perbaikan %s', self.code), 'res_model': 'repair.order', 'view_mode': 'list,form', 'domain': [('ticket_id', '=', self.id)]}

    def action_change_repair_warranty(self):
        self.ensure_one()
        repair = self._open_repair() or self.sudo().repair_ids.filtered(lambda r: r.state in OPEN)[:1]
        if not repair:
            raise UserError(self.env._('Tidak ada perbaikan yang masih berjalan di tiket ini.'))
        wizard = self.env['clickerp.repair.warranty'].create({'ticket_id': self.id, 'repair_number': repair.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ubah Garansi Perbaikan'), 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def _repair_activities(self):
        kind = self.env.ref(ACTIVITY, raise_if_not_found=False)
        return self.sudo().activity_ids.filtered(lambda a: kind and a.activity_type_id == kind)

    def _repair_closed(self, repair):
        """Hanya agen yang diberi tahu. Pelanggan dikabari oleh agen, bukan oleh sistem."""
        for ticket in self:
            done = repair.state == 'done'
            ticket.message_post(body=self.env._('Perbaikan %s selesai.', repair.name) if done else self.env._('Perbaikan %s dibatalkan.', repair.name), subtype_xmlid='mail.mt_note')
            if not ticket.closed and ticket.user_id and not ticket._repair_activities():
                ticket.activity_schedule(ACTIVITY, user_id=ticket.user_id.id,
                                         summary=self.env._('Kabari pelanggan: perbaikannya selesai') if done else self.env._('Perbaikan dibatalkan, tentukan langkah berikutnya'))

    def _on_stage_entered(self):
        super()._on_stage_entered()
        if self.stage_id.fold:
            self._repair_activities().action_feedback(feedback=self.env._('Tiket ditutup.'))
