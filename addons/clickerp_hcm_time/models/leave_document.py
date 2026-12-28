"""Berkas pendukung cuti: pengajuannya tetap tersimpan tanpa berkas, tetapi ditagih sampai berkasnya ada."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

MINE, HR = 'hcm_leave_document', 'hcm_leave_document_hr'
STATES = ('confirm', 'validate1', 'validate')
PAST = 31       # hari; cuti yang sudah lama berlalu saat fitur ini dipasang tidak ditagih mundur
OFFICER = 'hr_holidays.group_hr_holidays_user'


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    technical_usage = fields.Selection(selection_add=[(MINE, 'Berkas Cuti Belum Dilampirkan'), (HR, 'Berkas Cuti Karyawan Belum Lengkap')])


class HrLeave(models.Model):
    _inherit = 'hr.leave'

    hcm_document_waived = fields.Boolean('Berkas Tidak Diperlukan', copy=False, tracking=True)
    hcm_requested_on = fields.Date('Diajukan Pada', readonly=True, copy=False, default=lambda s: s.env['hcm.reminder']._today(s.env.company))
    hcm_document_missing = fields.Boolean('Berkas Belum Ada', compute='_compute_hcm_document')
    hcm_document_due = fields.Date('Lampirkan Paling Lambat', compute='_compute_hcm_document')

    @api.depends('state', 'work_entry_type_id.support_document', 'attachment_ids', 'hcm_document_waived', 'request_date_from', 'hcm_requested_on')
    def _compute_hcm_document(self):
        for leave in self:
            row = leave.sudo()
            company = row.employee_id.company_id or self.env.company
            first = max(filter(None, [row.request_date_from, row.hcm_requested_on]), default=False)      # yang diajukan belakangan tetap mendapat waktu
            leave.hcm_document_missing = row.state in STATES and row.work_entry_type_id.support_document and not row.hcm_document_waived and not row.attachment_ids
            leave.hcm_document_due = first and first + timedelta(days=self.env['hcm.policy']._for(company).leave_document_days)

    @api.model
    def _hcm_document_domain(self, company):
        since = self.env['hcm.reminder']._today(company) - timedelta(days=PAST + self.env['hcm.policy']._for(company).leave_document_days)
        return [('employee_id.company_id', '=', company.id), ('employee_id.active', '=', True), ('state', 'in', STATES), ('request_date_to', '>=', since),
                ('work_entry_type_id.support_document', '=', True), ('hcm_document_waived', '=', False), ('attachment_ids', '=', False)]

    # ------------------------------------------------------------------ pengingat mengikuti keadaannya
    @api.model
    def _hcm_follow_documents(self, company):
        """Semua yang belum lengkap, dan yang pengingatnya masih terbuka padahal sudah tidak perlu."""
        opened = self.env['mail.activity'].sudo().search([('res_model', '=', self._name), ('technical_usage', 'in', [MINE, HR])])
        leaves = self.sudo().browse(opened.mapped('res_id')).exists().filtered(lambda l: l.employee_id.company_id == company)
        (leaves | self.sudo().search(self._hcm_document_domain(company)))._hcm_sync_document()

    def _hcm_sync_document(self):
        """Satu kegiatan untuk karyawannya, dan satu untuk SDM setelah lewat batasnya. Tampil di Pekerjaan Saya masing-masing.
        Kalimatnya tidak menyebut jenis cutinya, karena bisa berisi keterangan kesehatan; emailnya juga tidak dikirim."""
        for leave in self.sudo().exists():
            company = leave.employee_id.company_id or self.env.company
            late = leave.hcm_document_missing and self.env['hcm.reminder']._today(company) > leave.hcm_document_due
            person = leave.employee_id
            wanted = {MINE: person.user_id.filtered('active') if leave.hcm_document_missing else person.user_id.browse(), HR: leave._hcm_document_officer() if late else person.user_id.browse()}
            texts = {MINE: self.env._('Lampirkan berkas cuti Anda, %s', leave._hcm_span()), HR: self.env._('Berkas cuti %(name)s belum ada, %(span)s', name=person.name, span=leave._hcm_span())}
            for usage, user in wanted.items():
                todo = leave.activity_ids.filtered(lambda a, u=usage: a.technical_usage == u)
                keep = todo.filtered(lambda a, u=user: a.user_id == u)[:1]
                (todo - keep).unlink()
                if not user:
                    continue
                if not keep:
                    leave.with_context(mail_activity_quick_update=True).activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=texts[usage], date_deadline=leave.hcm_document_due, technical_usage=usage)
                elif keep.date_deadline != leave.hcm_document_due or keep.summary != texts[usage]:
                    keep.write({'date_deadline': leave.hcm_document_due, 'summary': texts[usage]})

    def _hcm_span(self):
        first, last = self.env['hcm.my.space']._day(self.request_date_from), self.env['hcm.my.space']._day(self.request_date_to)
        return first if first == last else f'{first} – {last}'

    def _hcm_document_officer(self):
        """Penerima pengingat SDM yang memang boleh membuka cuti. Yang tidak berhak dilewati, bukan diberi hak."""
        self.ensure_one()
        company = self.employee_id.company_id
        policy = self.env['hcm.policy']._for(company)
        fallback = self.env.ref(OFFICER).sudo().all_user_ids.sorted(lambda u: (u.has_group('base.group_system'), u.id))
        for user in [policy.reminder_user_id, self.employee_id.hr_responsible_id, *policy._hr_managers(), *fallback]:
            if policy._can_be_told(user) and company in user.company_ids and user.has_group(OFFICER) and user != self.employee_id.user_id:
                return user
        return self.env['res.users']

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and not self.env.user.has_group(OFFICER):
            for vals in vals_list:
                vals.pop('hcm_document_waived', None)
        leaves = super().create(vals_list)
        leaves._hcm_sync_document()
        return leaves

    def write(self, vals):
        if 'hcm_document_waived' in vals and not self.env.su and not self.env.user.has_group(OFFICER):
            raise AccessError(self.env._('Hanya petugas cuti yang bisa membebaskan berkasnya.'))
        res = super().write(vals)
        if {'state', 'work_entry_type_id', 'employee_id', 'request_date_from', 'request_date_to', 'attachment_ids', 'supported_attachment_ids', 'hcm_document_waived'} & set(vals):
            self._hcm_sync_document()
        return res

    # ------------------------------------------------------------------ tombol
    def _hcm_attach_action(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Lampirkan Berkas'), 'res_model': 'hcm.leave.document', 'views': [[False, 'form']], 'target': 'new', 'context': {'default_leave_id': self.id}}

    def action_hcm_attach_document(self):
        return self._hcm_attach_action()

    def action_hcm_waive_document(self):
        self.write({'hcm_document_waived': True})
        return True


class HcmLeaveDocument(models.TransientModel):
    """Karyawan tidak boleh mengubah cuti yang sudah disetujui, padahal surat dokter biasanya menyusul. Jendela ini hanya menambah berkasnya."""
    _name = 'hcm.leave.document'
    _description = 'Lampirkan Berkas Cuti'

    leave_id = fields.Many2one('hr.leave', 'Cuti', required=True, readonly=True, ondelete='cascade')
    file = fields.Binary('Berkas', required=True, help='Foto atau PDF, misalnya surat dokter.')
    file_name = fields.Char('Nama Berkas')

    def action_save(self):
        for row in self:
            leave = row.leave_id.sudo()
            if leave.employee_id.user_id != self.env.user and not self.env.user.has_group(OFFICER):
                raise AccessError(self.env._('Berkas cuti hanya bisa dilampirkan oleh karyawannya sendiri atau petugas cuti.'))
            if leave.state not in STATES:
                raise UserError(self.env._('Cuti ini sudah ditolak atau dibatalkan, jadi berkasnya tidak diperlukan lagi.'))
            self.env['ir.attachment'].sudo().create({'name': row.file_name or self.env._('Berkas cuti'), 'raw': row.file.content, 'res_model': leave._name, 'res_id': leave.id})
        return {'type': 'ir.actions.act_window_close'}


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    def _hcm_leaves(self):
        """Berkas cuti datang dari formulir, chatter, atau jendela Lampirkan Berkas; semuanya berujung di sini."""
        return self.env['hr.leave'].sudo().browse({a.res_id for a in self.sudo() if a.res_model == 'hr.leave' and a.res_id and not a.res_field})

    @api.model_create_multi
    def create(self, vals_list):
        files = super().create(vals_list)
        if leaves := files._hcm_leaves():
            leaves._hcm_sync_document()
        return files

    def write(self, vals):
        moved = {'res_id', 'res_model'} & set(vals)
        before = self._hcm_leaves() if moved else None
        res = super().write(vals)
        if moved and (leaves := before | self._hcm_leaves()):
            leaves.invalidate_recordset(['attachment_ids'])
            leaves._hcm_sync_document()
        return res

    def unlink(self):
        leaves = self._hcm_leaves()
        res = super().unlink()
        if leaves:
            leaves.invalidate_recordset(['attachment_ids'])
            leaves._hcm_sync_document()
        return res


class HrWorkEntryType(models.Model):
    _inherit = 'hr.work.entry.type'

    def write(self, vals):
        res = super().write(vals)
        if 'support_document' in vals:
            for company in self.env['hcm.policy'].sudo().search([]).company_id:
                self.env['hr.leave'].sudo()._hcm_follow_documents(company)
        return res


class HcmReminder(models.Model):
    _inherit = 'hcm.reminder'

    @api.model
    def _radar_steps(self):
        return [*super()._radar_steps(), self._radar_leave_documents]

    def _radar_leave_documents(self, policy):
        self.env['hr.leave'].sudo()._hcm_follow_documents(policy.company_id)
