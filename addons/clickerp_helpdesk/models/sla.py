from datetime import timedelta

from odoo import api, fields, models
from odoo.tools import SQL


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
    reached_on = fields.Datetime('Tercapai Pada', help='Diisi juga bila targetnya sudah terlewat, supaya lamanya tetap terlihat.')
    status = fields.Selection([('ongoing', 'Berjalan'), ('success', 'Berhasil'), ('failed', 'Gagal'), ('cancelled', 'Tiket Dibatalkan')], default='ongoing', required=True)
    hours_to_reach = fields.Float('Jam hingga Tercapai', compute='_compute_hours', store=True, aggregator='avg')

    @api.depends('reached_on', 'ticket_id.create_date')
    def _compute_hours(self):
        for rec in self:
            start = rec.ticket_id.create_date
            rec.hours_to_reach = (rec.reached_on - start).total_seconds() / 3600 if rec.reached_on and start else 0.0

    def _read_group_select(self, table, aggregate_spec):
        """Target yang belum tercapai tidak ikut rata-rata; nol di sana berarti belum ada waktunya."""
        if aggregate_spec == 'hours_to_reach:avg':
            return SQL('AVG(%s) FILTER (WHERE %s IS NOT NULL)', table.hours_to_reach, table.reached_on)
        return super()._read_group_select(table, aggregate_spec)

    def _on_ticket_stage(self, stage, now):
        """Catat hasil target saat tiketnya masuk ke sebuah tahap. Yang terlanjur gagal tetap gagal, tetapi waktu selesainya tetap dicatat."""
        if stage.is_cancel:
            self.filtered(lambda l: l.status == 'ongoing').write({'status': 'cancelled'})
            return
        self.filtered(lambda l: l.status == 'cancelled').write({'status': 'ongoing'})
        for line in self.filtered(lambda l: not l.reached_on and stage.sequence >= l.sla_id.stage_id.sequence):
            late = line.status == 'failed' or (line.deadline and line.deadline < now)
            line.write({'status': 'failed' if late else 'success', 'reached_on': now})

    @api.model
    def _fill_history(self):
        """Lengkapi catatan lama. Waktu yang tidak bisa dipastikan dibiarkan kosong."""
        late = self.search([('status', '=', 'failed'), ('reached_on', '=', False), ('ticket_id.close_date', '!=', False),
                            ('ticket_id.stage_id.is_cancel', '=', False), ('sla_id.stage_id.fold', '=', True)])
        for line in late:
            line.reached_on = line.ticket_id.close_date
        cancelled = self.search([('status', '=', 'success'), ('ticket_id.stage_id.is_cancel', '=', True)])
        cancelled = cancelled.filtered(lambda l: not l.reached_on or not l.ticket_id.close_date or l.reached_on >= l.ticket_id.close_date)
        cancelled.write({'status': 'cancelled', 'reached_on': False})
        return len(late), len(cancelled)

    @api.model
    def _cron_fail_overdue(self):
        overdue = self.search([('status', '=', 'ongoing'), ('deadline', '<', fields.Datetime.now())])
        overdue.write({'status': 'failed'})
        return len(overdue)
