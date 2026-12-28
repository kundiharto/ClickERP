"""Kartu Jadwal Saya di Kepegawaian Saya. Karyawan tidak perlu akses Planning: yang dibaca hanya shiftnya sendiri dan shift yang memang bisa ia ambil.
Aturan mengambil, menukar, dan melepas tetap milik Planning; di sini hanya pintunya."""
from datetime import datetime, time, timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from .attendance_import import to_local, to_utc, tz_of

DAYS_AHEAD = 7
OPEN_SHOWN = 10


class HcmMySpace(models.AbstractModel):
    _inherit = 'hcm.my.space'

    @api.model
    def _section_names(self):
        names = super()._section_names()
        at = names.index('attendance') + 1
        return [*names[:at], 'shift', *names[at:]]

    # ------------------------------------------------------------------ yang boleh dibaca
    def _my_shifts(self, employee):
        """Shift terbit milik orang ini yang belum selesai."""
        return self.env['clickerp.planning.slot'].sudo().search([
            ('resource_id', '=', employee.resource_id.id), ('state', '=', 'published'), ('end_datetime', '>', fields.Datetime.now())], order='start_datetime') if employee.resource_id else self.env['clickerp.planning.slot']

    def _section_shift(self, employee):
        _, Slot, tz = self.env._, self.env['clickerp.planning.slot'].sudo(), tz_of(employee)
        mine, free = self._my_shifts(employee), Slot._takeable(employee)
        if not mine and not free:
            return None
        when = lambda slot: self.env['res.company']._clickerp_period_text(slot.start_datetime, slot.end_datetime, tz.key)
        until = to_utc(datetime.combine(to_local(fields.Datetime.now(), tz).date() + timedelta(days=DAYS_AHEAD + 1), time.min), tz)
        soon, notes = mine.filtered(lambda s: s.start_datetime < until), []
        if not soon:
            notes.append(_('Tidak ada shift Anda dalam %(days)s hari ke depan. Berikutnya: %(when)s.', days=DAYS_AHEAD, when=when(mine[0])) if mine else _('Tidak ada shift Anda dalam %s hari ke depan.', DAYS_AHEAD))
        if len(free) > OPEN_SHOWN:
            notes.append(_('Masih ada %s shift terbuka lain sesudahnya.', len(free) - OPEN_SHOWN))
        rows = [{'name': when(s), 'sub': s.role_id.name or '', 'badge': _('minta tukar') if s.request_to_switch else _('bentrok cuti') if s.leave_conflict else '', 'tone': 'warning', 'buttons': self._shift_buttons(s)} for s in soon]
        rows += [{'name': when(s), 'sub': s.role_id.name or '', 'badge': _('rekan minta tukar') if s.resource_id else _('terbuka'), 'tone': 'info',
                  'buttons': [{'label': _('Saya Ambil'), 'method': 'take_shift', 'args': [s.id], 'primary': True}]} for s in free[:OPEN_SHOWN]]
        return {'title': _('Jadwal Saya'), 'icon': 'calendar_today', 'rows': rows, 'note': ' '.join(notes) or False}

    def _shift_buttons(self, slot):
        """Tombol untuk shift sendiri, sama dengan layar Planning: bila pelepasan shift dinyalakan, ia menggantikan tukar shift."""
        _ = self.env._
        if slot.start_datetime <= fields.Datetime.now():
            return []
        if slot._settings()['allow_unassign']:
            return [{'label': _('Saya Tidak Bisa Hadir'), 'method': 'release_shift', 'args': [slot.id]}] if slot._can_release() else []
        if slot.request_to_switch:
            return [{'label': _('Batalkan Permintaan Tukar'), 'method': 'cancel_shift_switch', 'args': [slot.id]}]
        return [{'label': _('Minta Tukar'), 'method': 'ask_shift_switch', 'args': [slot.id]}] if slot.role_id else []

    # ------------------------------------------------------------------ yang boleh dilakukan
    def _allowed_shift(self, shifts, slot_id):
        """Nomornya datang dari peramban. Di luar yang boleh, jawabannya selalu sama, supaya jadwal orang lain tidak bisa ditebak."""
        slot = shifts.filtered(lambda s: s.id == slot_id)
        if not slot:
            raise UserError(self.env._('Shift ini tidak lagi tersedia bagi Anda. Lihat daftar terbarunya, atau hubungi pengatur jadwal.'))
        return slot

    @api.model
    def take_shift(self, slot_id):
        employee = self.env.user.employee_id.sudo()
        slot = self._allowed_shift(self.env['clickerp.planning.slot'].sudo()._takeable(employee), slot_id)
        if slot.resource_id:
            slot.action_take_switch()
        else:
            slot.action_take_open()
        return self.get_data()

    @api.model
    def ask_shift_switch(self, slot_id):
        self._allowed_shift(self._my_shifts(self.env.user.employee_id.sudo()), slot_id).action_ask_switch()
        return self.get_data()

    @api.model
    def cancel_shift_switch(self, slot_id):
        self._allowed_shift(self._my_shifts(self.env.user.employee_id.sudo()), slot_id).action_cancel_switch()
        return self.get_data()

    @api.model
    def release_shift(self, slot_id):
        self._allowed_shift(self._my_shifts(self.env.user.employee_id.sudo()), slot_id).action_unassign()
        return self.get_data()
