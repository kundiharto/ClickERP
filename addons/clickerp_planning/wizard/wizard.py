from odoo import api, fields, models
from odoo.exceptions import UserError


class SendWizard(models.TransientModel):
    _name = 'clickerp.planning.send.wizard'
    _description = 'Terbitkan dan Kirim Jadwal'

    date_from = fields.Date('Dari', required=True, default=lambda s: fields.Date.context_today(s))
    date_to = fields.Date('Sampai', required=True, default=lambda s: fields.Date.add(fields.Date.context_today(s), days=6))
    include_open = fields.Boolean('Sertakan Shift Terbuka', default=True)
    employee_ids = fields.Many2many('hr.employee', 'clickerp_planning_send_emp_rel', 'wizard_id', 'employee_id', string='Karyawan')
    shift_count = fields.Integer('Jumlah Shift', compute='_compute_shifts')
    conflict_text = fields.Text(compute='_compute_shifts')
    open_conflicts = fields.Boolean('Jadikan Shift Terbuka', default=True,
                                    help='Shift yang jatuh pada cuti dilepas dari orangnya, supaya bisa diambil rekannya.')

    def _domain(self):
        self.ensure_one()
        start = fields.Datetime.to_datetime(self.date_from)
        end = fields.Datetime.to_datetime(fields.Date.add(self.date_to, days=1))
        base = [('start_datetime', '<', end), ('end_datetime', '>', start)]
        resource_ids = self.employee_ids.resource_id.ids if self.employee_ids else []
        owner = [('resource_id', 'in', resource_ids)] if self.employee_ids else [('resource_id', '!=', False)]
        if self.include_open:
            return base + ['|', ('resource_id', '=', False)] + owner
        return base + owner

    @api.depends('date_from', 'date_to', 'include_open', 'employee_ids')
    def _compute_shifts(self):
        Slot = self.env['clickerp.planning.slot']
        for rec in self:
            slots = Slot.search(rec._domain()) if rec.date_from and rec.date_to else Slot
            rec.shift_count = len(slots)
            lines = []
            for employee, clash in rec._conflicts(slots).grouped('employee_id').items():
                lines.append(f"{employee.sudo().name}: {clash._days_text(clash.mapped('start_datetime'))}")
            rec.conflict_text = '\n'.join(sorted(lines)) or False

    def _conflicts(self, slots):
        """Shift yang belum lewat dan jatuh pada cuti orangnya."""
        now = fields.Datetime.now()
        return slots.filtered(lambda s: s.end_datetime > now and s.leave_conflict)

    def action_publish(self, send=False):
        self.ensure_one()
        if self.date_to < self.date_from:
            raise UserError(self.env._('Tanggal akhir harus setelah tanggal awal.'))
        slots = self.env['clickerp.planning.slot'].search(self._domain())
        clash = self._conflicts(slots) if self.open_conflicts else slots.browse()
        clash.with_context(planning_known=True).write({'resource_id': False, 'request_to_switch': False})
        employees = slots.employee_id
        moved = slots.filtered('needs_notice')
        former = moved.told_employee_id - employees
        if send:
            employees_mail = employees | former
            missing = employees_mail.filtered(lambda e: not e.work_email)
            if missing:
                raise UserError(self.env._('Isi email kerja untuk: %s.', ', '.join(missing.mapped('name'))))
        slots.action_publish()
        if send:
            # Pemegang lama yang tidak ikut mendapat jadwal baru tetap harus tahu bahwa shiftnya sudah dilepas.
            moved._send_changes(only=former.sudo())
            for emp in employees:
                slots._send_schedule_mail(emp, slots.filtered(lambda s: s.employee_id == emp))
            slots._mark_told()
        message = self.env._('%s shift diterbitkan.', len(slots))
        if clash:
            message += ' ' + self.env._('%s di antaranya menjadi shift terbuka karena orangnya cuti.', len(clash))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': self.env._('Jadwal'), 'message': message, 'type': 'success', 'sticky': False, 'next': {'type': 'ir.actions.act_window_close'}}}

    def action_publish_send(self):
        return self.action_publish(send=True)


class PlanningSettings(models.TransientModel):
    _name = 'clickerp.planning.settings'
    _description = 'Pengaturan Planning'

    allow_unassign = fields.Boolean('Izinkan Pelepasan Shift ("Saya tidak bisa hadir")')
    unassign_days = fields.Integer('Batas (hari sebelum shift)', default=3)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        param = self.env['ir.config_parameter'].sudo()
        res['allow_unassign'] = param.get_bool('clickerp_planning.allow_unassign')
        res['unassign_days'] = param.get_int('clickerp_planning.unassign_days', 3)
        return res

    def action_save(self):
        param = self.env['ir.config_parameter'].sudo()
        param.set_bool('clickerp_planning.allow_unassign', self.allow_unassign)
        param.set_int('clickerp_planning.unassign_days', max(self.unassign_days, 0))
        return {'type': 'ir.actions.act_window_close'}
