from datetime import timedelta

from odoo import api, fields, models


class PlanFieldTask(models.TransientModel):
    _name = 'clickerp.fsm.plan.task'
    _description = 'Buat Tugas Lapangan'

    ticket_id = fields.Many2one('clickerp.helpdesk.ticket', required=True, ondelete='cascade')
    partner_id = fields.Many2one(related='ticket_id.partner_id')
    user_id = fields.Many2one('res.users', 'Teknisi', help='Boleh dikosongkan bila orangnya belum diputuskan.', domain=lambda self: [
        ('share', '=', False), ('all_group_ids', 'in', self.env.ref('project.group_project_user').id)])
    suggestion = fields.Char(compute='_compute_suggestion')
    start = fields.Datetime('Jadwal Mulai')
    end = fields.Datetime('Jadwal Selesai')

    @api.depends('ticket_id', 'user_id')
    def _compute_suggestion(self):
        for wizard in self:
            last = wizard.ticket_id._last_field_task()
            technician = last._field_technician()
            wizard.suggestion = self.env._('%(who)s terakhir menangani pelanggan ini (%(task)s).', who=technician.name, task=last.name) \
                if technician and technician == wizard.user_id else False

    @api.onchange('start')
    def _onchange_start(self):
        if self.start and (not self.end or self.end <= self.start):
            self.end = self.start + timedelta(hours=2)

    def action_create_task(self):
        self.ensure_one()
        return self.ticket_id.action_create_fsm_task(self.user_id, self.start, self.end)
