"""Setujui dengan Perubahan untuk pengajuan SDM yang punya alur sendiri, tanpa lewat modul Persetujuan."""
from odoo import api, fields, models

from odoo.addons.clickerp_approvals.models.adjust import MODES, term


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    adjust_mode = fields.Selection(MODES, 'Penyetuju Boleh Mengubah', default='down', required=True, tracking=True,
                                   help='Berlaku untuk koreksi absensi, kasbon, dan permintaan tambahan orang. Cuti, lembur, dan pengeluaran selalu bisa dibetulkan penyetujunya.')
    adjust_confirm_leave = fields.Boolean('Cuti yang Diubah Menunggu Karyawan', default=True, tracking=True,
                                          help='Bila penyetuju mengubah jenis atau tanggalnya, cutinya baru berlaku setelah karyawan menerimanya.')
    adjust_confirm_overtime = fields.Boolean('Lembur yang Diubah Menunggu Karyawan', tracking=True)
    adjust_confirm_correction = fields.Boolean('Koreksi Absen yang Diubah Menunggu Karyawan', tracking=True)


class HcmAdjust(models.AbstractModel):
    _name = 'hcm.adjust'
    _description = 'Pengajuan SDM yang Bisa Dibetulkan Penyetuju'
    _inherit = ['clickerp.approval.adjust']

    _adjust_names = ()          # isian yang dinilai
    _adjust_confirm = False     # kolom Kebijakan SDM yang menunggu karyawannya
    _adjust_free = False        # penyetujunya sudah bebas mengubah; yang ditambahkan hanya catatan dan kabarnya

    def _adjust_mode(self):
        return 'free' if self._adjust_free else self.env['hcm.policy'].sudo()._for(self.company_id).adjust_mode

    def _adjust_effect(self):
        return 'confirm' if self._adjust_confirm and self.env['hcm.policy'].sudo()._for(self.company_id)[self._adjust_confirm] else 'now'

    def _adjust_owner(self):
        return self.sudo().employee_id.user_id.sudo(False)

    def _adjust_depends(self):
        return list(self._adjust_names)

    def _adjust_waits(self):
        """Sedang menunggu keputusan."""
        return self.state == 'submitted'

    def write(self, vals):
        if {'state', 'approval_state'} & vals.keys():       # diputuskan, ditarik, atau dibatalkan: tidak ada lagi yang menunggu pemohon
            waiting = self.filtered(lambda rec: rec.sudo().adjust_waiting)
            if waiting:
                waiting._adjust_close_activity()
                super(HcmAdjust, waiting.sudo()).write({'adjust_waiting': False})
            if vals.get('state') == 'draft' or vals.get('approval_state', True) is False:
                super(HcmAdjust, self.sudo()).write({'adjust_asked': False, 'adjust_accepted': False, 'adjust_note': False})
        if self.env.su or not set(self._adjust_names) & vals.keys():
            return super().write(vals)
        waiting = self.filtered(lambda rec: rec._adjust_waits())
        deciding = waiting.filtered(lambda rec: rec._adjust_open())
        result = super().write(vals)
        deciding._adjust_check()
        (waiting - deciding)._adjust_freeze()     # dibetulkan pemiliknya sendiri: itulah yang diminta
        return result

    def _adjust_pause(self):
        """Yang harus menunggu karyawannya menerima. Sisanya boleh langsung disetujui."""
        held = self.browse()
        for rec in self:
            if rec.sudo().adjust_asked and rec._adjust_waits():
                rec._adjust_check(final=True)
                if rec._adjust_hold():
                    held |= rec
        return held


class OvertimeRequest(models.Model):
    _name = 'hr.overtime.request'
    _inherit = ['hr.overtime.request', 'hcm.adjust']

    _adjust_names = ('date', 'hour_from', 'hour_to')
    _adjust_confirm = 'adjust_confirm_overtime'
    _adjust_free = True

    def _adjust_terms(self):
        _, env = self.env._, self.env
        return {'date': term(env, _('Tanggal'), self.date, 'date'), 'from': term(env, _('Mulai Jam'), self.hour_from, 'hour'), 'to': term(env, _('Sampai Jam'), self.hour_to, 'hour'),
                'hours': term(env, _('Lama'), self.hours, 'hour')}

    def _adjust_decider(self):
        return self.can_approve and self.state == 'submitted'

    def action_submit(self):
        drafts = self.filtered(lambda r: r.state == 'draft')
        result = super().action_submit()
        drafts.filtered(lambda r: r.state == 'submitted')._adjust_freeze()
        return result

    def action_approve(self):
        self._check_may_decide()
        ready = self - self._adjust_pause()
        changed = ready.filtered(lambda r: r._adjust_waits() and r._adjust_diff())
        result = super(OvertimeRequest, ready - changed).action_approve()
        super(OvertimeRequest, changed.with_context(adjust_told=True)).action_approve()
        for request in changed:
            request._adjust_done()
        return result

    def _tell_employee(self, text):
        return None if self.env.context.get('adjust_told') else super()._tell_employee(text)


class AttendanceCorrection(models.Model):
    _name = 'hcm.attendance.correction'
    _inherit = ['hcm.attendance.correction', 'hcm.adjust']

    _adjust_names = ('hour_in', 'hour_out')
    _adjust_confirm = 'adjust_confirm_correction'

    def _adjust_terms(self):
        _, env, clock = self.env._, self.env, lambda value: term(self.env, '', value, 'hour')['text']
        # Yang dibatasi adalah lamanya di kantor; jam masuk yang lebih siang berarti berkurang, bukan bertambah.
        return {'in': term(env, _('Jam Masuk'), round(self.hour_in, 4), text=clock(self.hour_in)), 'out': term(env, _('Jam Keluar'), round(self.hour_out, 4), text=clock(self.hour_out)),
                'hours': term(env, _('Lama di Kantor'), (self.hour_out - self.hour_in) % 24, 'hour')}

    def _adjust_decider(self):
        return self.can_decide


class HrLeave(models.Model):
    _name = 'hr.leave'
    _inherit = ['hr.leave', 'hcm.adjust']

    _adjust_names = ('work_entry_type_id', 'request_date_from', 'request_date_to', 'request_hour_from', 'request_hour_to', 'request_date_from_period', 'request_date_to_period',
                     'request_date_hour_from', 'request_date_hour_to', 'request_duration')
    _adjust_confirm = 'adjust_confirm_leave'
    _adjust_free = True

    def _adjust_depends(self):
        return ['work_entry_type_id', 'request_date_from', 'request_date_to', 'request_hour_from', 'request_hour_to', 'request_date_from_period', 'request_date_to_period', 'number_of_days',
                'number_of_hours']

    def _adjust_terms(self):
        _, env, unit, out = self.env._, self.env, self.work_entry_type_request_unit, {}
        out['type'] = term(env, _('Jenis'), self.work_entry_type_id.id, text=self.work_entry_type_id.sudo().name)
        out['from'], out['to'] = term(env, _('Mulai'), self.request_date_from, 'date'), term(env, _('Sampai'), self.request_date_to, 'date')
        if unit == 'hour':
            out['hour_from'], out['hour_to'] = term(env, _('Mulai Jam'), self.request_hour_from, 'hour'), term(env, _('Sampai Jam'), self.request_hour_to, 'hour')
        elif unit == 'half_day':
            names = {'am': _('pagi'), 'pm': _('siang')}
            for key, label in (('from', _('Mulai Bagian')), ('to', _('Sampai Bagian'))):
                part = self[f'request_date_{key}_period']
                out[f'part_{key}'] = term(env, label, part, text=names.get(part, '-'))
        out['days'] = term(env, _('Lama'), self.number_of_hours if unit == 'hour' else self.number_of_days, 'number', unit=_('jam') if unit == 'hour' else _('hari'))
        return out

    def _adjust_waits(self):
        return self.state in ('confirm', 'validate1')

    def _adjust_decider(self):
        user = self.env.user
        return self._adjust_waits() and self.sudo().employee_id.user_id != user and self.create_uid != user and (self.can_approve or self.can_validate)

    @api.model_create_multi
    def create(self, vals_list):
        leaves = super().create(vals_list)
        leaves.filtered(lambda leave: leave.state == 'confirm')._adjust_freeze()
        return leaves

    def _move_validate_leave_to_confirm(self):
        result = super()._move_validate_leave_to_confirm()
        self._adjust_freeze()
        return result

    def action_approve(self, check_state=True):
        for leave in self if check_state else ():
            if not (leave.can_validate or leave.can_approve):
                return super().action_approve(check_state)        # pesan penolakannya dari sana
        ready = self - (self._adjust_pause() if check_state else self.browse())
        if not ready:
            return True
        result = super(HrLeave, ready).action_approve(check_state)
        for leave in ready.filtered(lambda leave: leave.state == 'validate' and leave.sudo().adjust_asked):
            leave._adjust_done()
            leave.sudo().adjust_asked = False       # suntingan sesudah disetujui bukan lagi perubahan penyetuju
        return result
