from odoo import api, fields, models

from ..models.policy import MANAGER


class RepairRequest(models.TransientModel):
    _inherit = 'clickerp.repair.request'

    decision_note = fields.Char(compute='_compute_decision_note', compute_sudo=True)

    def _needs_decision(self):
        """Garansinya diketik sendiri dan yang meminta bukan manajer."""
        self.ensure_one()
        ticket = self.ticket_id
        return not self.env.user.has_group(MANAGER) and self.env['clickerp.warranty.policy']._for(ticket.company_id or self.env.company).manual_rule == 'manager' and ticket._warranty_typed()

    @api.depends('ticket_id')
    def _compute_decision_note(self):
        for rec in self:
            rec.decision_note = self.env._('Tanggal atau masa garansinya diketik sendiri, jadi Manajer Layanan yang memutuskan. Sampai diputuskan, perbaikannya tercatat berbayar.') if rec._needs_decision() else False

    def action_confirm(self):
        self.ensure_one()
        ticket = self.ticket_id
        waiting, before = self._needs_decision(), ticket.sudo().repair_ids
        res = super().action_confirm()
        repair = ticket.sudo().repair_ids - before
        if waiting and repair:
            repair.write({'under_warranty': False, 'warranty_pending': True, 'warranty_basis': self.env._('Menunggu keputusan Manajer Layanan. %s', ticket.sudo().warranty_note or '')})
            leader, managers = ticket.sudo().team_id.user_id if 'user_id' in ticket.team_id._fields else self.env['res.users'], self.env.ref(MANAGER).sudo().all_user_ids.filtered(lambda u: u.active and not u.share)
            person = leader if leader in managers else managers.filtered(lambda u: repair.company_id in u.company_ids)[:1]
            if person:
                ticket.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=person.id, summary=self.env._('Putuskan garansi perbaikan %s', repair.name),
                                                note=self.env._('Garansinya diketik sendiri oleh %s. Klik “Ubah Garansi Perbaikan” di tiketnya, lalu tulis alasannya.', self.env.user.name))
            ticket.message_post(body=self.env._('Garansi perbaikan %s menunggu keputusan Manajer Layanan.', repair.name), subtype_xmlid='mail.mt_note')
        return res


class RepairWarranty(models.TransientModel):
    _inherit = 'clickerp.repair.warranty'

    def action_confirm(self):
        repair, kept = self._repair(), self._repair().under_warranty == self.covered
        res = super().action_confirm()
        if repair.warranty_pending:
            if kept:
                repair.write({'warranty_basis': self.env._('Diputuskan %(user)s: %(reason)s', user=self.env.user.name, reason=self.reason)})
            repair.warranty_pending = False
            title = self.env._('Putuskan garansi perbaikan %s', repair.name)
            self.sudo().ticket_id.activity_ids.filtered(lambda a: a.summary == title).action_feedback(feedback=self.reason)
        return res
