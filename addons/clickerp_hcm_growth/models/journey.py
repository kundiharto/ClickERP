"""Perjalanan karyawan: dirangkum dari catatan yang sudah ada saat dibuka, jadi tidak ada riwayat kedua yang bisa berbeda."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_hcm.lib.text import plain

KINDS = [('join', 'Bergabung'), ('contract', 'Kontrak'), ('position', 'Jabatan'), ('department', 'Departemen'), ('salary', 'Gaji'), ('leave', 'Cuti'), ('training', 'Pelatihan'), ('certificate', 'Sertifikat'),
         ('review', 'Penilaian'), ('achievement', 'Penghargaan'), ('warning', 'Peringatan'), ('leaving', 'Keluar')]


class HcmEmployeeNote(models.Model):
    _name = 'hcm.employee.note'
    _description = 'Penghargaan dan Peringatan'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'

    name = fields.Char('Tentang', required=True, tracking=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, ondelete='cascade', tracking=True)
    company_id = fields.Many2one(related='employee_id.company_id', store=True, index=True)
    kind = fields.Selection([('achievement', 'Penghargaan'), ('warning', 'Peringatan')], 'Jenis', default='achievement', required=True, tracking=True)
    level = fields.Selection([('talk', 'Teguran lisan'), ('sp1', 'Surat Peringatan 1'), ('sp2', 'Surat Peringatan 2'), ('sp3', 'Surat Peringatan 3')], 'Tingkat', tracking=True)
    date = fields.Date('Tanggal', required=True, default=fields.Date.context_today, tracking=True)
    date_to = fields.Date('Berlaku Sampai', tracking=True)
    note = fields.Text('Penjelasan')
    attachment = fields.Binary('Berkas', attachment=True)
    attachment_name = fields.Char()


class HcmJourneyEvent(models.TransientModel):
    _name = 'hcm.journey.event'
    _description = 'Perjalanan Karyawan'
    _order = 'date desc, id desc'

    employee_id = fields.Many2one('hr.employee', 'Karyawan', readonly=True, ondelete='cascade')
    date = fields.Date('Tanggal', readonly=True)
    kind = fields.Selection(KINDS, 'Jenis', readonly=True)
    name = fields.Char('Kejadian', readonly=True)
    detail = fields.Char('Rincian', readonly=True)

    @api.model
    def _collect(self, employee):
        """[(tanggal, jenis, kejadian, rincian)]. Pemanggil sudah memastikan haknya; gaji hanya untuk yang boleh melihat gaji."""
        _, person, rows = self.env._, employee.sudo(), []
        money = self.env.user.has_group('clickerp_payroll.group_payroll_user') or person.user_id == self.env.user
        add = lambda day, kind, name, detail='': day and rows.append((day, kind, name, detail or ''))
        previous = None
        for version in person.version_ids.sorted('date_version'):
            day = version.date_version
            if not previous:
                add(person.hcm_join_date or version.contract_date_start or day, 'join', _('Mulai bekerja'), ' · '.join(filter(None, [version.job_id.name, version.department_id.name])))
            else:
                if version.job_id != previous.job_id:
                    add(day, 'position', _('Menjadi %s', version.job_id.name or '-'), _('sebelumnya %s', previous.job_id.name) if previous.job_id else '')
                if version.department_id != previous.department_id:
                    add(day, 'department', _('Pindah ke %s', version.department_id.name or '-'), _('sebelumnya %s', previous.department_id.name) if previous.department_id else '')
                if version.contract_date_start and version.contract_date_start != previous.contract_date_start or version.contract_date_end != previous.contract_date_end:
                    add(version.contract_date_start or day, 'contract', _('Kontrak baru atau diperpanjang'), _('sampai %s', version.contract_date_end) if version.contract_date_end else _('tanpa tanggal akhir'))
                if money and version.wage != previous.wage:
                    add(day, 'salary', _('Gaji pokok berubah'), _('dari %(old)s menjadi %(new)s', old=formatLang(self.env, previous.wage, currency_obj=person.currency_id), new=formatLang(self.env, version.wage, currency_obj=person.currency_id)))
            previous = version
        years = {}
        for leave in self.env['hr.leave'].sudo().search([('employee_id', '=', person.id), ('state', '=', 'validate')]):
            years.setdefault(leave.request_date_from.year, []).append(leave)
        for leaves in years.values():
            add(max(l.request_date_from for l in leaves), 'leave', _('Cuti tahun %s', max(l.request_date_from for l in leaves).year), _('%(days)s hari dalam %(times)s kali', days=plain(sum(l.number_of_days for l in leaves)), times=len(leaves)))
        for line in person.resume_line_ids.filtered('is_course'):
            add(line.date_end or line.date_start, 'training', line.name)
        for skill in person.employee_skill_ids.filtered('is_certification'):
            add(skill.valid_from, 'certificate', skill.skill_id.name, _('berlaku sampai %s', skill.valid_to) if skill.valid_to else '')
        for review in self.env['hr.appraisal'].sudo().search([('employee_id', '=', person.id), ('state', '=', 'done')]):
            add(review.date_close, 'review', _('Penilaian selesai'), _('nilai akhir %s', f'{review.hcm_final:.0f}') if review.hcm_status == 'complete' else '')
        for note in self.env['hcm.employee.note'].sudo().search([('employee_id', '=', person.id)]):
            add(note.date, note.kind, note.name, dict(note._fields['level'].selection).get(note.level, ''))
        if person.departure_date:
            add(person.departure_date, 'leaving', _('Hari terakhir'), '')
        return sorted(rows, key=lambda r: r[0], reverse=True)

    @api.model
    def _open_for(self, employee):
        user, person = self.env.user, employee.sudo()
        if not person:
            raise UserError(self.env._('Akun Anda belum terhubung ke data karyawan. Minta bagian SDM menghubungkannya.'))
        boss, seen = person.parent_id, person
        while boss and boss.user_id != user and boss not in seen:
            boss, seen = boss.parent_id, seen | boss
        if not (user.has_group('hr.group_hr_user') or person.user_id == user or boss and boss.user_id == user):
            raise AccessError(self.env._('Perjalanan karyawan hanya untuk orangnya sendiri, atasannya, dan bagian SDM.'))
        self.search([('employee_id', '=', person.id), ('create_uid', '=', user.id)]).unlink()
        self.create([{'employee_id': person.id, 'date': day, 'kind': kind, 'name': name, 'detail': detail} for day, kind, name, detail in self._collect(person)])
        return {'type': 'ir.actions.act_window', 'name': self.env._('Perjalanan %s', person.name), 'res_model': self._name, 'view_mode': 'list', 'domain': [('employee_id', '=', person.id), ('create_uid', '=', user.id)]}


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    def action_hcm_journey(self):
        self.ensure_one()
        return self.env['hcm.journey.event']._open_for(self)
