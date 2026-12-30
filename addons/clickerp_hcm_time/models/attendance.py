from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error

from ..lib.geo import distance

NOW = timedelta(minutes=2)      # selisih wajar antara menekan tombol dan tersimpan


class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    hcm_import_id = fields.Many2one('hcm.attendance.import', 'Dari Berkas', readonly=True, copy=False, index='btree_not_null', ondelete='set null')
    hcm_single = fields.Boolean('Hanya Satu Kali Absen', readonly=True, copy=False, help='Mesin hanya mencatat satu waktu hari itu, jadi jam kerjanya belum diketahui.')
    hcm_area = fields.Selection([('inside', 'Di Area'), ('outside', 'Di Luar Area'), ('unknown', 'Lokasi Tidak Diketahui')], 'Area Absen', readonly=True, copy=False)
    hcm_area_id = fields.Many2one('hcm.work.area', 'Tempat', readonly=True, copy=False, ondelete='set null')

    def _hcm_spans(self):
        """[(catatan induk, masuk, keluar)] menurut jam masuk. Aturan waktu memecah satu kehadiran menjadi jam biasa dan lembur;
        di sini pecahannya disatukan lagi. Keluar kosong berarti belum absen keluar atau hanya sekali absen."""
        spans = []
        for parts in self.grouped(lambda r: r._hcm_source()).items():
            source, own = parts[0], parts[1].filtered(lambda r: r.time_rule_id.threshold_operator != 'less_than')
            own |= source
            stop = False if source.hcm_single or not all(r.check_out for r in own) else max(own.mapped('check_out'))
            spans.append((source, min(own.mapped('check_in')), stop))
        return sorted(spans, key=lambda span: span[1])

    def _hcm_source(self):
        self.ensure_one()
        row = self
        while row.source_attendance_id:
            row = row.source_attendance_id
        return row

    def _hcm_check_own_edit(self, vals_list, creating=False):
        """Absen sendiri hanya dicatat pada saat terjadinya. Selebihnya lewat Koreksi Absensi."""
        user = self.env.user
        if self.env.su or user.has_group('hr_attendance.group_hr_attendance_manager'):
            return
        now, Employee = fields.Datetime.now(), self.env['hr.employee'].sudo()
        rows = [(Employee.browse(v.get('employee_id') or user.employee_id.id), v, None) for v in vals_list] if creating else [(r.sudo().employee_id, vals_list[0], r) for r in self]
        for employee, vals, row in rows:
            if employee.user_id != user or not {'check_in', 'check_out', 'break_duration', 'employee_id'} & set(vals):
                continue
            if not self.env['hcm.policy']._for(employee.company_id).self_edit_lock:
                continue
            times = [fields.Datetime.to_datetime(vals[name]) for name in ('check_in', 'check_out') if vals.get(name)]
            live = all(abs(now - moment) <= NOW for moment in times)
            closing = row and not row.check_out and set(vals) & {'check_in', 'check_out', 'employee_id'} == {'check_out'} and times
            if not live or not (creating or closing):
                raise UserError(self.env._('Jam absen Anda sendiri tidak bisa diubah langsung. Buat Koreksi Absensi supaya diputuskan atasan Anda.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._hcm_check_own_edit(vals_list, creating=True)
        return super().create(vals_list)

    def write(self, vals):
        self._hcm_check_own_edit([vals])
        if vals.get('check_out') and 'hcm_single' not in vals and any(r.hcm_single for r in self):
            vals = dict(vals, hcm_single=False)
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _hcm_unlink_own(self):
        if not self.env.su and not self.env.user.has_group('hr_attendance.group_hr_attendance_manager') and self.sudo().filtered(
                lambda r: r.employee_id.user_id == self.env.user and self.env['hcm.policy']._for(r.employee_id.company_id).self_edit_lock):
            raise UserError(self.env._('Absen Anda sendiri tidak bisa dihapus. Buat Koreksi Absensi bila catatannya salah.'))


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    hcm_location_consent = fields.Datetime('Menyetujui Pencatatan Lokasi', readonly=True, copy=False, groups='hr.group_hr_user')

    def _hcm_set_location_consent(self, agree):
        """Hanya oleh pemiliknya sendiri. Persetujuan yang ditarik langsung berlaku untuk absen berikutnya."""
        self.ensure_one()
        person = self.sudo()
        if person.user_id != self.env.user:
            raise UserError(self.env._('Persetujuan lokasi hanya bisa diberikan oleh karyawannya sendiri.'))
        if bool(person.hcm_location_consent) == bool(agree):
            return
        person.hcm_location_consent = fields.Datetime.now() if agree else False
        notice = self.env['hcm.policy']._for(person.company_id).location_notice
        person.message_post(body=self.env._('%(name)s menyetujui pencatatan lokasi saat absen. Pemberitahuan yang dibaca: %(text)s', name=person.name, text=notice or '-') if agree
                            else self.env._('%s menarik persetujuan pencatatan lokasi saat absen.', person.name))

    def _hcm_locate(self, policy, latitude, longitude):
        """(status, area terdekat, jarak dalam meter)."""
        areas = policy.area_ids.filtered(lambda a: not a.department_ids or self.sudo().department_id in a.department_ids)
        if not latitude and not longitude or not areas:
            return 'unknown', areas.browse(), 0
        meters, area = min(((distance(latitude, longitude, a.latitude, a.longitude), a) for a in areas), key=lambda pair: pair[0] - pair[1].radius)
        return ('inside' if meters <= area.radius else 'outside'), area, round(meters)

    def _attendance_action_change(self, geo_information=None, check_in_image_data=None):
        self.ensure_one()
        person, policy = self.sudo(), self.env['hcm.policy']._for(self.sudo().company_id)
        geo, status, area, meters = dict(geo_information or {}), False, self.env['hcm.work.area'], 0
        if geo.get('mode') == 'kiosk':          # perangkatnya sendiri sudah di tempat kerja
            return super()._attendance_action_change(geo_information, check_in_image_data)
        agreed = policy.location_mode != 'off' and person.hcm_location_consent
        if policy.location_mode == 'area':
            status, area, meters = person._hcm_locate(policy, *((geo.get('latitude'), geo.get('longitude')) if agreed else (None, None)))
            if policy.area_rule == 'block' and status != 'inside':
                if not agreed:
                    raise guide_error(self.env, self.env._('Absen dicocokkan dengan tempat kerja. Setujui dulu pencatatan lokasi di Kepegawaian Saya, lalu coba lagi.'),
                                      'clickerp_hcm.action_my_space', self.env._('Buka Kepegawaian Saya'), operation='read')
                if status == 'unknown':
                    raise UserError(self.env._('Lokasi Anda tidak terbaca. Izinkan peramban memakai lokasi, lalu coba lagi. Bila tetap gagal, buat Koreksi Absensi.'))
                raise UserError(self.env._('Anda berada sekitar %(meters)s meter dari %(place)s, di luar area absen. Bila sedang bertugas di luar, buat Koreksi Absensi.', meters=meters, place=area.name))
        if geo and not agreed:
            geo.update({key: False for key in ('latitude', 'longitude', 'location') if key in geo})
        checking_in = person.attendance_state != 'checked_in'
        notification = super()._attendance_action_change(geo, check_in_image_data)
        if status:
            row = self.env['hr.attendance'].sudo().search([('employee_id', '=', self.id), ('source_attendance_id', '=', False)], order='check_in desc', limit=1)
            if checking_in or status == 'outside':
                row.write({'hcm_area': status, 'hcm_area_id': area.id})
            if status == 'outside' and not notification:
                notification = {'type': 'warning', 'message': self.env._('Tercatat, tetapi Anda berada sekitar %(meters)s meter dari %(place)s. Bagian SDM akan memeriksanya.', meters=meters, place=area.name)}
        return notification
