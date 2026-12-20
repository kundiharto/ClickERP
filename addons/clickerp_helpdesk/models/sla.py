from datetime import timedelta

from odoo import api, fields, models


class HelpdeskSla(models.Model):
    _name = 'clickerp.helpdesk.sla'
    _description = 'Kebijakan SLA'
    _order = 'team_id, id'

    name = fields.Char('Nama Kebijakan', required=True)
    team_id = fields.Many2one('clickerp.helpdesk.team', 'Tim Helpdesk', required=True, ondelete='cascade')
    priority = fields.Selection([('0', 'Semua'), ('1', 'Penting (★)'), ('2', 'Tinggi (★★)'), ('3', 'Mendesak (★★★)')],
                                'Prioritas Minimum', default='0', required=True,
                                help='SLA berlaku bila prioritas tiket sama atau lebih tinggi.')
    tag_ids = fields.Many2many('clickerp.helpdesk.tag', 'clickerp_hd_sla_tag_rel', 'sla_id', 'tag_id', string='Label')
    partner_ids = fields.Many2many('res.partner', 'clickerp_hd_sla_partner_rel', 'sla_id', 'partner_id', string='Pelanggan')
    stage_id = fields.Many2one('clickerp.helpdesk.stage', 'Capai Tahap', required=True)
    time_hours = fields.Float('Dalam (jam kerja)', required=True, default=8.0)
    exclude_stage_ids = fields.Many2many('clickerp.helpdesk.stage', 'clickerp_hd_sla_excl_rel', 'sla_id', 'stage_id',
                                         string='Tahap Dikecualikan', help='Dicatat; waktu di tahap ini belum mengurangi tenggat (batas v1).')
    company_id = fields.Many2one(related='team_id.company_id', store=True)

    def _matches(self, ticket):
        self.ensure_one()
        if ticket.team_id != self.team_id or int(ticket.priority or 0) < int(self.priority):
            return False
        if self.tag_ids and not (self.tag_ids & ticket.tag_ids):
            return False
        if self.partner_ids and ticket.partner_id not in self.partner_ids:
            return False
        return True

    def _deadline_from(self, start):
        self.ensure_one()
        calendar = self.team_id.resource_calendar_id or self.team_id.company_id.resource_calendar_id
        deadline = False
        if calendar:
            try:
                deadline = calendar.plan_hours(self.time_hours, start, compute_leaves=True)
            except Exception:
                deadline = False
        return deadline or start + timedelta(hours=self.time_hours)


class HelpdeskTicketSla(models.Model):
    _name = 'clickerp.helpdesk.ticket.sla'
    _description = 'Status SLA Tiket'
    _order = 'deadline'

    ticket_id = fields.Many2one('clickerp.helpdesk.ticket', required=True, ondelete='cascade', index=True)
    sla_id = fields.Many2one('clickerp.helpdesk.sla', required=True, ondelete='cascade')
    team_id = fields.Many2one(related='ticket_id.team_id', store=True)
    deadline = fields.Datetime('Tenggat')
    reached_on = fields.Datetime('Tercapai Pada')
    status = fields.Selection([('ongoing', 'Berjalan'), ('success', 'Berhasil'), ('failed', 'Gagal')], default='ongoing', required=True)
    hours_to_reach = fields.Float('Jam hingga Tercapai', compute='_compute_hours', store=True)

    @api.depends('reached_on', 'ticket_id.create_date')
    def _compute_hours(self):
        for rec in self:
            start = rec.ticket_id.create_date
            rec.hours_to_reach = (rec.reached_on - start).total_seconds() / 3600 if rec.reached_on and start else 0.0

    @api.model
    def _cron_fail_overdue(self):
        overdue = self.search([('status', '=', 'ongoing'), ('deadline', '<', fields.Datetime.now())])
        overdue.write({'status': 'failed'})
        return len(overdue)
