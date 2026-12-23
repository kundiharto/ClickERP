from datetime import datetime, timedelta

from dateutil.relativedelta import relativedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import html_escape

UNITS = [('day', 'Hari'), ('week', 'Minggu'), ('month', 'Bulan')]
DEFAULT_REPEAT_MONTHS = 6
MAX_OCCURRENCES = 400


class PlanningRole(models.Model):
    _name = 'clickerp.planning.role'
    _description = 'Peran Planning'
    _order = 'sequence, id'

    name = fields.Char('Peran', required=True, translate=True)
    sequence = fields.Integer(default=10)
    color = fields.Integer('Warna', default=1)
    active = fields.Boolean(default=True)
    resource_ids = fields.Many2many('resource.resource', 'clickerp_planning_role_resource_rel', 'role_id', 'resource_id',
                                    string='Material', domain=[('resource_type', '=', 'material')])
    employee_ids = fields.Many2many('hr.employee', 'clickerp_planning_emp_role_rel', 'role_id', 'employee_id', string='Karyawan')

    _unique_name = models.Constraint('unique(name)', 'Nama peran harus unik.')


class PlanningTemplate(models.Model):
    _name = 'clickerp.planning.template'
    _description = 'Templat Shift'
    _order = 'role_id, start_time'

    name = fields.Char(compute='_compute_name', store=True)
    role_id = fields.Many2one('clickerp.planning.role', 'Peran')
    start_time = fields.Float('Jam Mulai', default=8.0, required=True)
    duration = fields.Float('Durasi (jam)', default=8.0, required=True)
    span_days = fields.Integer('Rentang (hari)', default=1, help='Untuk shift lintas hari.')
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)

    @api.depends('role_id', 'start_time', 'duration')
    def _compute_name(self):
        for rec in self:
            start = '%02d:%02d' % divmod(int(round(rec.start_time * 60)), 60)
            end_minutes = int(round((rec.start_time + rec.duration) * 60)) % (24 * 60)
            rec.name = '%s – %s%s' % (start, '%02d:%02d' % divmod(end_minutes, 60), ' ' + rec.role_id.name if rec.role_id else '')

    @api.constrains('start_time', 'duration', 'span_days')
    def _check_template(self):
        for rec in self:
            if not (0 <= rec.start_time < 24) or rec.duration <= 0 or rec.span_days < 1:
                raise ValidationError(self.env._('Jam mulai harus 0–24, durasi positif, dan rentang minimal 1 hari.'))


class PlanningSlot(models.Model):
    _name = 'clickerp.planning.slot'
    _description = 'Shift'
    _inherit = ['mail.thread', 'clickerp.smartfill.mixin']
    _order = 'start_datetime, id'

    _zf_ui_tier = {'resource_id': 'primary', 'role_id': 'primary', 'template_id': 'primary', 'start_datetime': 'primary', 'end_datetime': 'primary',
                   'allocated_percentage': 'secondary', 'name': 'secondary', 'repeat': 'secondary', 'company_id': 'advanced'}
    _zf_derived = {'end_datetime': 'templat', 'role_id': 'templat'}
    _zf_preset_fields = ['role_id', 'allocated_percentage', 'repeat', 'repeat_interval', 'repeat_unit']

    name = fields.Char('Catatan', tracking=False)
    display = fields.Char(compute='_compute_display', store=True)
    resource_id = fields.Many2one('resource.resource', 'Sumber Daya', index=True, tracking=True,
                                  help='Karyawan atau material. Kosong = shift terbuka.')
    employee_id = fields.Many2one('hr.employee', compute='_compute_employee', store=True, string='Karyawan')
    role_id = fields.Many2one('clickerp.planning.role', 'Peran', tracking=True)
    template_id = fields.Many2one('clickerp.planning.template', 'Templat')
    start_datetime = fields.Datetime('Mulai', required=True, tracking=True)
    end_datetime = fields.Datetime('Selesai', required=True, tracking=True)
    allocated_percentage = fields.Float('Alokasi (%)', default=100.0)
    allocated_hours = fields.Float('Jam Teralokasi', compute='_compute_allocated_hours', store=True)
    state = fields.Selection([('draft', 'Draf'), ('published', 'Terbit')], 'Status', default='draft', tracking=True, index=True)
    publish_date = fields.Datetime(copy=False)
    is_open = fields.Boolean('Shift Terbuka', compute='_compute_is_open', store=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    color = fields.Integer(related='role_id.color')

    repeat = fields.Boolean('Ulangi')
    repeat_interval = fields.Integer('Ulangi Tiap', default=1)
    repeat_unit = fields.Selection(UNITS, 'Satuan', default='week')
    repeat_until = fields.Date('Ulangi Sampai', help='Kosong = 6 bulan ke depan.')
    recurrence_uid = fields.Char(copy=False, index=True)

    request_to_switch = fields.Boolean('Minta Tukar', copy=False, tracking=True)
    leave_conflict = fields.Boolean('Bentrok Cuti', compute='_compute_leave_conflict')
    overlap_warning = fields.Boolean(compute='_compute_overlap')
    mine = fields.Boolean(compute='_compute_mine')

    # ------------------------------------------------------------------ compute
    @api.depends('resource_id')
    def _compute_employee(self):
        for rec in self:
            rec.employee_id = self.env['hr.employee'].sudo().search([('resource_id', '=', rec.resource_id.id)], limit=1) if rec.resource_id else False

    @api.depends('resource_id')
    def _compute_is_open(self):
        for rec in self:
            rec.is_open = not rec.resource_id

    @api.depends('resource_id', 'role_id', 'start_datetime', 'end_datetime')
    def _compute_display(self):
        for rec in self:
            who = rec.resource_id.name or self.env._('Terbuka')
            rec.display = '%s%s' % (who, (' · ' + rec.role_id.name) if rec.role_id else '')

    @api.depends('start_datetime', 'end_datetime', 'resource_id', 'allocated_percentage')
    def _compute_allocated_hours(self):
        for rec in self:
            if not (rec.start_datetime and rec.end_datetime) or rec.end_datetime <= rec.start_datetime:
                rec.allocated_hours = 0.0
                continue
            total = (rec.end_datetime - rec.start_datetime).total_seconds() / 3600
            hours = total
            if rec.resource_id.calendar_id and rec.resource_id.resource_type == 'user':
                # shift yang seluruhnya di luar jam kerja (malam, akhir pekan) tetap dihitung penuh
                hours = rec._calendar_hours(rec.resource_id) or total
            rec.allocated_hours = hours * rec.allocated_percentage / 100.0

    def _calendar_hours(self, resource, compute_leaves=False):
        """Jam shift ini yang jatuh pada jam kerja `resource`, menurut zona waktu orangnya."""
        self.ensure_one()
        zone = pytz.timezone(resource.tz or 'UTC')
        start, end = (pytz.utc.localize(value).astimezone(zone) for value in (self.start_datetime, self.end_datetime))
        return resource.calendar_id.get_work_hours_count(start, end, compute_leaves=compute_leaves)

    def get_time_text(self):
        """Waktu shift menurut zona waktu orangnya; dipakai templat email."""
        self.ensure_one()
        return self.env['res.company']._clickerp_period_text(self.start_datetime, self.end_datetime, self.resource_id.tz)

    def _compute_leave_conflict(self):
        for rec in self:
            conflict = False
            if rec.employee_id and 'hr.leave' in self.env and rec.start_datetime and rec.end_datetime:
                conflict = bool(self.env['hr.leave'].sudo().search_count([
                    ('employee_id', '=', rec.employee_id.id), ('state', '=', 'validate'),
                    ('date_from', '<', rec.end_datetime), ('date_to', '>', rec.start_datetime)]))
            rec.leave_conflict = conflict

    def _compute_overlap(self):
        for rec in self:
            rec.overlap_warning = bool(rec._overlapping())

    @api.depends_context('uid')
    def _compute_mine(self):
        for rec in self:
            rec.mine = bool(rec.employee_id and rec.employee_id.user_id == self.env.user)

    def _overlapping(self):
        self.ensure_one()
        if not self.resource_id or not (self.start_datetime and self.end_datetime):
            return self.browse()
        return self.sudo().search([('resource_id', '=', self.resource_id.id), ('id', '!=', self.id or 0),
                                   ('start_datetime', '<', self.end_datetime), ('end_datetime', '>', self.start_datetime)])

    @api.constrains('start_datetime', 'end_datetime', 'resource_id', 'allocated_percentage')
    def _check_slot(self):
        for rec in self:
            if rec.end_datetime <= rec.start_datetime:
                raise ValidationError(self.env._('Waktu selesai harus setelah waktu mulai.'))
            if not (0 < rec.allocated_percentage <= 100):
                raise ValidationError(self.env._('Alokasi harus antara 0 dan 100%.'))
            clash = rec._overlapping()
            if clash:
                raise ValidationError(self.env._('%(who)s sudah punya shift yang bentrok pada waktu tersebut.', who=rec.resource_id.name))

    # ------------------------------------------------------------------ templat
    @api.onchange('template_id')
    def _onchange_template(self):
        if self.template_id and self.start_datetime:
            # jam templat adalah jam setempat pengguna, bukan UTC
            tz = pytz.timezone(self.env.user.tz or 'UTC')
            day = pytz.utc.localize(self.start_datetime).astimezone(tz).replace(tzinfo=None, hour=0, minute=0, second=0)
            start = tz.localize(day + timedelta(hours=self.template_id.start_time)).astimezone(pytz.utc).replace(tzinfo=None)
            self.start_datetime = start
            self.end_datetime = start + timedelta(hours=self.template_id.duration, days=self.template_id.span_days - 1)
            if self.template_id.role_id and not self.role_id:
                self.role_id = self.template_id.role_id

    @api.onchange('start_datetime')
    def _onchange_start_keeps_end_valid(self):
        if self.start_datetime and self.end_datetime and self.end_datetime <= self.start_datetime:
            tpl = self.template_id
            self.end_datetime = self.start_datetime + timedelta(hours=tpl.duration or 8, days=(tpl.span_days or 1) - 1)

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('template_id') and not vals.get('end_datetime'):
                tpl = self.env['clickerp.planning.template'].browse(vals['template_id'])
                start = fields.Datetime.to_datetime(vals['start_datetime'])
                vals['end_datetime'] = start + timedelta(hours=tpl.duration, days=tpl.span_days - 1)
                vals.setdefault('role_id', tpl.role_id.id)
        slots = super().create(vals_list)
        for slot in slots.filtered('repeat'):
            slot._generate_recurrence()
        return slots

    def _generate_recurrence(self):
        self.ensure_one()
        if self.repeat_interval < 1:
            raise UserError(self.env._('Interval pengulangan minimal 1.'))
        until = self.repeat_until or fields.Date.add(fields.Date.context_today(self), months=DEFAULT_REPEAT_MONTHS)
        uid = self.recurrence_uid or 'rec-%s' % self.id
        self.recurrence_uid = uid
        delta = relativedelta(**{self.repeat_unit + 's': self.repeat_interval})
        copies, n = [], 1
        start, end = self.start_datetime, self.end_datetime
        while True:
            start, end = start + delta, end + delta
            if start.date() > until or n > MAX_OCCURRENCES:
                break
            copies.append({'resource_id': self.resource_id.id, 'role_id': self.role_id.id, 'start_datetime': start, 'end_datetime': end,
                           'allocated_percentage': self.allocated_percentage, 'name': self.name, 'repeat': False,
                           'recurrence_uid': uid, 'template_id': self.template_id.id, 'state': 'draft'})
            n += 1
        # lewati kejadian yang bentrok alih-alih menggagalkan seluruhnya
        created = self.browse()
        for vals in copies:
            try:
                with self.env.cr.savepoint():
                    created |= self.create([vals])
            except ValidationError:
                continue
        self.repeat = False
        return created

    # ------------------------------------------------------------------ penerbitan
    def action_publish(self):
        self.write({'state': 'published', 'publish_date': fields.Datetime.now()})
        return True

    def action_unpublish(self):
        self.write({'state': 'draft'})
        return True

    def action_open_send_wizard(self):
        wiz = self.env['clickerp.planning.send.wizard'].create({})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kirim Jadwal'), 'res_model': wiz._name, 'res_id': wiz.id, 'view_mode': 'form', 'target': 'new'}

    # ------------------------------------------------------------------ tukar / lepas / ambil
    def _settings(self):
        param = self.env['ir.config_parameter'].sudo()
        return {'allow_unassign': param.get_bool('clickerp_planning.allow_unassign'),
                'unassign_days': param.get_int('clickerp_planning.unassign_days', 3)}

    def _my_employee(self):
        return self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid)], limit=1)

    def _check_mine_future(self):
        self.ensure_one()
        emp = self._my_employee()
        if not emp or self.employee_id != emp:
            raise AccessError(self.env._('Ini bukan shift Anda.'))
        if self.state != 'published':
            raise UserError(self.env._('Shift belum diterbitkan.'))
        if self.start_datetime <= fields.Datetime.now():
            raise UserError(self.env._('Shift yang sudah lewat tidak dapat diubah.'))
        return emp

    def action_ask_switch(self):
        for rec in self:
            if rec._settings()['allow_unassign']:
                raise UserError(self.env._('Tukar shift digantikan fitur "Saya Tidak Bisa Hadir" karena pelepasan shift diaktifkan.'))
            if not rec.role_id:
                raise UserError(self.env._('Shift tanpa peran tidak dapat ditukar.'))
            rec._check_mine_future()
            rec.sudo().request_to_switch = True
        return True

    def action_cancel_switch(self):
        for rec in self:
            rec._check_mine_future()
            rec.sudo().request_to_switch = False
        return True

    def _can_take(self, emp):
        self.ensure_one()
        if not emp or (self.role_id and self.role_id not in emp.sudo().planning_role_ids):
            raise UserError(self.env._('Anda tidak memiliki peran "%s".', self.role_id.name))
        busy = self.sudo().search_count([('resource_id', '=', emp.resource_id.id), ('id', '!=', self.id),
                                         ('start_datetime', '<', self.end_datetime), ('end_datetime', '>', self.start_datetime)])
        if busy:
            raise UserError(self.env._('Anda sudah punya shift pada waktu tersebut.'))

    def action_take_switch(self):
        """'Saya ambil': karyawan lain dengan peran yang sama mengambil shift yang diminta tukar."""
        for rec in self:
            if not rec.request_to_switch:
                raise UserError(self.env._('Shift ini tidak sedang diminta tukar.'))
            emp = rec._my_employee()
            if emp and emp == rec.employee_id:
                raise UserError(self.env._('Anda tidak dapat mengambil shift Anda sendiri.'))
            rec._can_take(emp)
            rec.sudo().write({'resource_id': emp.resource_id.id, 'request_to_switch': False})
            rec.sudo().message_post(body=self.env._('Shift diambil alih oleh %s.', emp.name))
        return True

    def action_take_open(self):
        for rec in self:
            if not rec.is_open or rec.state != 'published':
                raise UserError(self.env._('Hanya shift terbuka yang sudah terbit yang dapat diambil.'))
            emp = rec._my_employee()
            rec._can_take(emp)
            rec.sudo().resource_id = emp.resource_id
        return True

    def action_unassign(self):
        """'Saya tidak bisa hadir': shift kembali menjadi shift terbuka (bila diizinkan dan sebelum batas hari)."""
        for rec in self:
            conf = rec._settings()
            if not conf['allow_unassign']:
                raise UserError(self.env._('Pelepasan shift tidak diaktifkan.'))
            rec._check_mine_future()
            if rec.start_datetime - timedelta(days=conf['unassign_days']) < fields.Datetime.now():
                raise UserError(self.env._('Batas pelepasan shift adalah %s hari sebelum mulai.', conf['unassign_days']))
            rec.sudo().write({'resource_id': False, 'request_to_switch': False})
        return True

    # ------------------------------------------------------------------ rencana otomatis
    def action_auto_plan(self):
        """Isi shift terbuka dengan karyawan berperan sama yang bebas, beban terendah lebih dulu. Mengembalikan jumlah terisi."""
        assigned = 0
        for slot in self.filtered(lambda s: s.is_open).sorted('start_datetime'):
            candidates = self.env['hr.employee'].sudo().search([('active', '=', True)])
            if slot.role_id:
                candidates = candidates.filtered(lambda e: slot.role_id in e.planning_role_ids)
            best, best_load = None, None
            for emp in candidates:
                if not emp.resource_id:
                    continue
                probe = slot.sudo().search_count([('resource_id', '=', emp.resource_id.id), ('start_datetime', '<', slot.end_datetime),
                                                  ('end_datetime', '>', slot.start_datetime)])
                if probe:
                    continue
                if 'hr.leave' in self.env and self.env['hr.leave'].sudo().search_count([
                        ('employee_id', '=', emp.id), ('state', '=', 'validate'),
                        ('date_from', '<', slot.end_datetime), ('date_to', '>', slot.start_datetime)]):
                    continue
                if emp.resource_id.calendar_id and not slot._calendar_hours(emp.resource_id, compute_leaves=True):
                    continue
                zone = pytz.timezone(emp.resource_id.tz or 'UTC')
                local = pytz.utc.localize(slot.start_datetime).astimezone(zone).replace(tzinfo=None, hour=0, minute=0, second=0)
                week_start = zone.localize(local - timedelta(days=local.weekday())).astimezone(pytz.utc).replace(tzinfo=None)
                load = sum(self.sudo().search([('resource_id', '=', emp.resource_id.id), ('start_datetime', '>=', week_start),
                                               ('start_datetime', '<', week_start + timedelta(days=7))]).mapped('allocated_hours'))
                if best is None or load < best_load:
                    best, best_load = emp, load
            if best:
                slot.resource_id = best.resource_id
                assigned += 1
        return assigned

    # ------------------------------------------------------------------ grid (UI jadwal)
    @api.model
    def planning_grid(self, date_from, days=7):
        """Data untuk tampilan jadwal: baris sumber daya + baris Shift Terbuka, kolom hari."""
        start = fields.Datetime.to_datetime(date_from).replace(hour=0, minute=0, second=0)
        end = start + timedelta(days=days)
        # margin 1 hari agar aman terhadap selisih zona waktu antara UTC dan tampilan pengguna
        slots = self.search([('start_datetime', '<', end + timedelta(days=1)), ('end_datetime', '>', start - timedelta(days=1))])
        rows = {}
        for slot in slots:
            key = slot.resource_id.id or 0
            row = rows.setdefault(key, {'id': key, 'name': slot.resource_id.name or self.env._('Shift Terbuka'), 'slots': []})
            row['slots'].append({
                'id': slot.id, 'start': fields.Datetime.to_string(slot.start_datetime), 'end': fields.Datetime.to_string(slot.end_datetime),
                'role': slot.role_id.name or '', 'color': slot.role_id.color or 0, 'state': slot.state, 'hours': slot.allocated_hours,
                'note': slot.name or '', 'conflict': slot.leave_conflict, 'switch': slot.request_to_switch})
        # sertakan karyawan tanpa shift pada periode bagi manajer
        if self.env.user.has_group('clickerp_planning.group_planning_manager'):
            for emp in self.env['hr.employee'].sudo().search([('active', '=', True)], limit=200):
                if emp.resource_id and emp.resource_id.id not in rows:
                    rows[emp.resource_id.id] = {'id': emp.resource_id.id, 'name': emp.name, 'slots': []}
        ordered = sorted(rows.values(), key=lambda r: (r['id'] != 0, r['name']))
        return {'from': fields.Datetime.to_string(start), 'days': days, 'rows': ordered,
                'can_manage': self.env.user.has_group('clickerp_planning.group_planning_manager')}

    # ------------------------------------------------------------------ kirim jadwal
    def _send_schedule_mail(self, employee, slots):
        self.env.ref('clickerp_planning.mail_template_schedule').clickerp_send(
            employee, employee.work_email, slot_ids=slots.sorted('start_datetime').ids)
