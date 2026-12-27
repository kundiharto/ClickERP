"""Jadwal kalibrasi alat standar, dibaca dari permintaan perawatan preventif yang masih terbuka supaya tidak ada jadwal kedua yang harus dirawat."""
import re
from datetime import datetime, time, timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import format_date

CLOSED = ('done', 'cancelled')
STANDARD = re.compile(r'\b(alat standar|alat ukur|kalibrasi|kalibrator)\b', re.I)
RULES = {'needs_calibration', 'calibration_months', 'calibration_warn_days', 'calibration_urgent_days'}
STATES = [('ok', 'Masih Berlaku'), ('soon', 'Mendekati Jadwal'), ('urgent', 'Segera'), ('late', 'Lewat Jadwal'), ('none', 'Belum Dijadwalkan')]


class EquipmentCategory(models.Model):
    _name = 'maintenance.equipment.category'
    _inherit = ['maintenance.equipment.category', 'mail.thread']

    needs_calibration = fields.Boolean('Ingatkan Kalibrasi', tracking=True, help='Alat di kategori ini dianggap alat standar yang harus dikalibrasi berkala.')
    calibration_months = fields.Integer('Kalibrasi Setiap (bulan)', default=12, tracking=True, help='Dipakai sebagai usulan saat menjadwalkan kalibrasi berikutnya.')
    calibration_warn_days = fields.Integer('Ingatkan Sebelum (hari)', default=30, tracking=True)
    calibration_urgent_days = fields.Integer('Dianggap Mendesak Sebelum (hari)', default=7, tracking=True)

    @api.constrains('calibration_months', 'calibration_warn_days', 'calibration_urgent_days')
    def _check_calibration_days(self):
        for rec in self:
            if rec.calibration_months < 1:
                raise ValidationError(self.env._('Jarak kalibrasi paling sedikit satu bulan.'))
            if not 0 <= rec.calibration_urgent_days <= rec.calibration_warn_days:
                raise ValidationError(self.env._('Batas mendesak harus antara 0 dan batas pengingat (%s hari).', rec.calibration_warn_days))

    def write(self, vals):
        # Manajer Mutu hanya mengatur kalibrasinya; nama, penanggung jawab, dan isi lain tetap milik pengelola perawatan.
        if not self.env.su and set(vals) - RULES and not self.env.user.has_group('maintenance.group_equipment_manager'):
            raise AccessError(self.env._('Manajer Mutu hanya dapat mengubah aturan kalibrasi pada kategori alat.'))
        return super().write(vals)

    @api.model
    def _enable_by_name(self):
        found = self.sudo().search([]).filtered(lambda c: STANDARD.search(c.with_context(lang='id_ID').name or '') or STANDARD.search(c.with_context(lang='en_US').name or ''))
        found.needs_calibration = True
        return found


class Equipment(models.Model):
    _inherit = 'maintenance.equipment'

    needs_calibration = fields.Boolean(related='category_id.needs_calibration', string='Alat Standar', store=True)
    calibration_due = fields.Date('Kalibrasi Berikutnya', compute='_compute_calibration', store=True, compute_sudo=True,
                                  help='Jadwal terdekat dari permintaan perawatan preventif yang masih terbuka.')
    calibration_last = fields.Date('Kalibrasi Terakhir', compute='_compute_calibration', store=True, compute_sudo=True)
    calibration_state = fields.Selection(STATES, 'Status Kalibrasi', compute='_compute_calibration_state')

    @api.depends('needs_calibration', 'maintenance_ids.maintenance_type', 'maintenance_ids.state', 'maintenance_ids.schedule_date', 'maintenance_ids.close_date')
    def _compute_calibration(self):
        for rec in self:
            planned = rec.maintenance_ids.filtered(lambda r: r.maintenance_type == 'preventive') if rec.needs_calibration else rec.maintenance_ids.browse()
            local = (rec.company_id or self.env.company)._clickerp_local_day
            rec.calibration_due = min((local(r.schedule_date) for r in planned if r.state not in CLOSED and r.schedule_date), default=False)
            rec.calibration_last = max((r.close_date for r in planned if r.state == 'done' and r.close_date), default=False)

    @api.depends('needs_calibration', 'calibration_due', 'category_id.calibration_warn_days', 'category_id.calibration_urgent_days')
    def _compute_calibration_state(self):
        for rec in self:
            days, rules = rec._calibration_days(), rec.category_id.sudo()
            if not rec.needs_calibration:
                rec.calibration_state = False
            elif days is None:
                rec.calibration_state = 'none'
            else:
                rec.calibration_state = 'late' if days < 0 else 'urgent' if days <= rules.calibration_urgent_days else 'soon' if days <= rules.calibration_warn_days else 'ok'

    def _calibration_days(self):
        """Sisa hari sampai jadwalnya; negatif bila sudah lewat, None bila belum dijadwalkan."""
        self.ensure_one()
        return (self.calibration_due - (self.company_id or self.env.company)._clickerp_local_day()).days if self.calibration_due else None

    def _calibration_warning(self):
        """Peringatan bagi yang akan memakai alat ini, atau False bila masih berlaku."""
        self.ensure_one()
        if not self.needs_calibration:
            return False
        if self.calibration_state == 'late':
            return self.env._('%(tool)s seharusnya dikalibrasi %(date)s. Hasil ukurnya belum tentu bisa dipakai.', tool=self.display_name, date=format_date(self.env, self.calibration_due))
        if self.calibration_state == 'none':
            return self.env._('%s belum punya jadwal kalibrasi, jadi masa berlakunya tidak diketahui.', self.display_name)
        return False

    def action_plan_calibration(self):
        """Formulir jadwal yang sudah terisi; pengguna tinggal memeriksa tanggalnya."""
        self.ensure_one()
        if not self.needs_calibration:
            raise UserError(self.env._('Nyalakan dulu “Ingatkan Kalibrasi” pada kategori alat ini.'))
        months = self.category_id.sudo().calibration_months
        today = (self.company_id or self.env.company)._clickerp_local_day()
        technician = self.technician_user_id or self.category_id.sudo().technician_user_id
        day = max(self.calibration_last + relativedelta(months=months), today) if self.calibration_last else today
        return {'type': 'ir.actions.act_window', 'name': self.env._('Jadwalkan Kalibrasi'), 'res_model': 'maintenance.request', 'view_mode': 'form', 'views': [(False, 'form')],
                'context': {'default_name': self.env._('Kalibrasi %s', self.name), 'default_equipment_id': self.id, 'default_maintenance_type': 'preventive',
                            'default_company_id': (self.company_id or self.env.company).id, 'default_user_ids': technician.ids, 'default_recurring_maintenance': True, 'default_repeat_interval': months, 'default_repeat_unit': 'month',
                            'default_schedule_date': fields.Datetime.to_string(datetime.combine(day, time(2)))}}   # 09.00 WIB

    @api.model
    def _calibration_to_do(self):
        """Alat standar aktif yang perlu perhatian, dari yang paling mendesak."""
        found = self.search([('needs_calibration', '=', True), ('scrap_date', '=', False), ('company_id', 'in', (False, self.env.company.id))])
        return found.filtered(lambda e: e.calibration_state != 'ok').sorted(lambda e: (not e.calibration_due, e.calibration_due or fields.Date.today() + timedelta(days=1), e.id))
