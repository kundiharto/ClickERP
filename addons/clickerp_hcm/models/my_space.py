import logging

from odoo import api, fields, models
from odoo.tools import format_date

_logger = logging.getLogger(__name__)


class HcmMySpace(models.AbstractModel):
    """Isi layar Kepegawaian Saya.

    Tidak pernah menerima nomor karyawan dari peramban: yang dibaca selalu data karyawan milik pengguna yang masuk.
    Modul lain menambah bagiannya lewat `_section_names`. Bagian yang gagal tidak menjatuhkan bagian lain.
    Baris boleh membawa `buttons` sendiri, bila tindakannya untuk baris itu saja.
    Tombol berisi `action`, `method` (dipanggil di model ini), atau `event` (diteruskan ke komponen lain di layar, beserta `detail`)."""
    _name = 'hcm.my.space'
    _description = 'Kepegawaian Saya'

    @api.model
    def _section_names(self):
        return ['onboarding', 'profile', 'payslip', 'asset', 'document', 'activity']

    @api.model
    def get_data(self):
        user = self.env.user
        employee = user.employee_id.sudo()
        if not employee:
            return {'employee': False, 'sections': [], 'message': self.env._('Akun Anda belum dihubungkan dengan data karyawan. Minta bagian SDM mengisi “Pengguna Terkait” pada data karyawan Anda.')}
        sections = []
        for name in self._section_names():
            try:
                with self.env.cr.savepoint():
                    section = getattr(self, f'_section_{name}')(employee)
            except Exception:  # noqa: BLE001 — satu bagian yang gagal tidak boleh menutup layar
                _logger.exception('Bagian %s di Kepegawaian Saya gagal dimuat', name)
                section = {'title': self.env._('Bagian ini gagal dimuat'), 'icon': 'error', 'status': 'error', 'note': self.env._('Coba muat ulang. Bila tetap gagal, kabari administrator.')}
            if section:
                sections.append({'key': name, 'status': 'available', 'note': False, 'facts': [], 'rows': [], 'buttons': [], **section})
        return {'employee': {'id': employee.id, 'name': employee.name, 'place': ' · '.join(filter(None, [employee.job_id.name, employee.department_id.name])), 'manager': employee.parent_id.name or '',
                             'image': f'/web/image/hr.employee.public/{employee.id}/avatar_128'}, 'sections': sections, 'message': False}

    # ------------------------------------------------------------------ alat
    def _day(self, value):
        return format_date(self.env, value) if value else ''

    @api.model
    def _open(self, name, model, domain=None, res_id=False, context=None, target='current'):
        views = [[False, 'form']] if res_id or domain is None else [[False, 'list'], [False, 'form']]
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'views': views, 'domain': domain or [], 'res_id': res_id, 'context': context or {}, 'target': target}

    # ------------------------------------------------------------------ bagian
    def _section_onboarding(self, employee):
        _, run = self.env._, employee.hcm_onboarding_ids.filtered(lambda o: o.state == 'open')[:1]
        if not run:
            return None
        mine = run.line_ids.filtered(lambda l: l.responsible == 'employee' and l.state == 'pending')
        return {'title': _('Hari-Hari Pertama'), 'icon': 'handshake', 'facts': [{'label': _('Kemajuan'), 'value': f'{run.progress}%'}, {'label': _('Target selesai'), 'value': self._day(run.date_due) or '-'}],
                'rows': [{'name': line.name, 'sub': line.guidance or ''} for line in mine], 'note': False if mine else _('Bagian Anda sudah lengkap. Sisanya dikerjakan SDM dan atasan.'),
                'buttons': [{'label': _('Lihat Langkahnya'), 'action': self._open(_('Masuk Kerja'), 'hcm.onboarding', res_id=run.id)}]}

    def _section_profile(self, employee):
        _ = self.env._
        wanted = {'private_phone': _('nomor HP'), 'private_email': _('email pribadi'), 'emergency_contact': _('kontak darurat'), 'emergency_phone': _('nomor kontak darurat')}
        missing = [label for name, label in wanted.items() if not employee[name]]
        waiting = self.env['hcm.bank.change'].sudo().search_count([('employee_id', '=', employee.id), ('state', '=', 'pending_verification')], limit=1)
        no_bank = not employee.primary_bank_account_id and not waiting
        if no_bank:
            missing.append(_('rekening gaji'))
        return {'title': _('Data Diri'), 'icon': 'badge', 'status': 'incomplete' if missing else 'available', 'note': _('Belum diisi: %s.', ', '.join(missing)) if missing else False,
                'facts': [{'label': _('Mulai bekerja'), 'value': self._day(employee.hcm_join_date) or _('belum dicatat')}, {'label': _('Masa kerja'), 'value': employee.hcm_tenure or '-'}],
                'buttons': [{'label': _('Perbarui Data Diri'), 'action': {**self.env['res.users'].action_get(), 'res_id': self.env.uid}, 'primary': bool(missing)},
                            {'label': _('Pengajuan Rekening Diproses') if waiting else _('Isi Rekening Gaji') if no_bank else _('Ganti Rekening Gaji'),
                             'action': self._open(_('Rekening Gaji'), 'hcm.bank.change', [('employee_id', '=', employee.id)] if waiting else None, context={'default_employee_id': employee.id})}]}

    def _section_payslip(self, employee):
        _ = self.env._
        domain = [('employee_id', '=', employee.id), ('state', 'in', ['validated', 'paid'])]
        slips = self.env['hr.payslip'].sudo().search(domain, order='date_to desc', limit=3)
        return {'title': _('Slip Gaji'), 'icon': 'receipt_long', 'note': False if slips else _('Belum ada slip yang selesai.'),
                'rows': [{'name': f'{self._day(s.date_from)} – {self._day(s.date_to)}', 'action': self._open(_('Slip Gaji'), 'hr.payslip', res_id=s.id)} for s in slips],
                'buttons': [{'label': _('Semua Slip'), 'action': self._open(_('Slip Gaji Saya'), 'hr.payslip', domain)}] if slips else []}

    def _section_asset(self, employee):
        _, held = self.env._, employee.hcm_handover_ids.filtered(lambda h: h.state == 'held')
        if not held:
            return None
        return {'title': _('Barang Kantor yang Saya Pegang'), 'icon': 'laptop',
                'rows': [{'name': h.equipment_id.name, 'sub': h.serial_no or '', 'badge': _('kembali %s', self._day(h.date_due)) if h.date_due else '', 'tone': 'warning' if h.date_due else '',
                          'action': self._open(_('Serah Terima'), 'hcm.asset.handover', res_id=h.id)} for h in held]}

    def _section_document(self, employee):
        _ = self.env._
        docs = employee.hcm_document_ids.filtered(lambda d: d.is_latest and d.type_id.employee_visible)
        labels, tones = dict(docs._fields['state']._description_selection(self.env)), {'expiring': 'warning', 'expired': 'danger', 'incomplete': 'warning'}
        return {'title': _('Dokumen Saya'), 'icon': 'folder', 'note': False if docs else _('Belum ada dokumen yang disimpan bagian SDM.'),
                'rows': [{'name': d.type_id.name, 'sub': _('berlaku sampai %s', self._day(d.date_expiry)) if d.date_expiry else '', 'badge': labels[d.state] if d.state in tones else '', 'tone': tones.get(d.state, ''),
                          'action': self._open(_('Dokumen'), 'hcm.document', res_id=d.id)} for d in docs.sorted(lambda d: (d.state not in tones, d.type_id.sequence))[:6]]}

    def _section_activity(self, employee):
        _, domain = self.env._, [('user_id', '=', self.env.uid)]
        todo, today = self.env['mail.activity'].search(domain, order='date_deadline', limit=5), fields.Date.context_today(self)
        if not todo:
            return None
        return {'title': _('Kegiatan Saya'), 'icon': 'checklist',
                'rows': [{'name': a.summary or a.activity_type_id.name or '', 'sub': a.res_name or '', 'badge': self._day(a.date_deadline), 'tone': 'danger' if a.date_deadline < today else '',
                          'action': self._open(a.res_name or _('Kegiatan'), a.res_model, res_id=a.res_id) if a.res_model and a.res_id else False} for a in todo]}
