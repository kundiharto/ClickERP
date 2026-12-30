from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error

from .stage import KINDS

ORDER = [key for key, _label in KINDS]
STATES = [*KINDS, ('rejected', 'Ditolak'), ('withdrawn', 'Mundur')]


class HrApplicant(models.Model):
    _inherit = 'hr.applicant'

    hcm_state = fields.Selection(STATES, 'Keadaan', compute='_compute_hcm_state', store=True, index=True)
    hcm_scorecard_ids = fields.One2many('hcm.interview.scorecard', 'applicant_id', 'Lembar Wawancara')
    hcm_card_count = fields.Integer('Lembar Terkirim', compute='_compute_hcm_cards', compute_sudo=True)
    hcm_score = fields.Float('Nilai Wawancara', compute='_compute_hcm_cards', compute_sudo=True, digits=(5, 1), groups='hr_recruitment.group_hr_recruitment_user')
    hcm_offer_answer = fields.Selection([('waiting', 'Menunggu Jawaban'), ('accepted', 'Menerima'), ('declined', 'Menolak')], 'Jawaban Pelamar', tracking=True, copy=False, groups='hr_recruitment.group_hr_recruitment_user')
    hcm_start_date = fields.Date('Mulai Bekerja', tracking=True, copy=False)
    hcm_missing = fields.Char('Yang Belum Ada', compute='_compute_hcm_missing', compute_sudo=True, groups='hr_recruitment.group_hr_recruitment_user')

    @api.depends('stage_id.hcm_kind', 'refuse_reason_id.hcm_withdrawn', 'refuse_reason_id')
    def _compute_hcm_state(self):
        for applicant in self:
            reason = applicant.refuse_reason_id
            applicant.hcm_state = ('withdrawn' if reason.hcm_withdrawn else 'rejected') if reason else applicant.stage_id.hcm_kind

    @api.depends('hcm_scorecard_ids.state', 'hcm_scorecard_ids.score')
    def _compute_hcm_cards(self):
        for applicant in self:
            cards = applicant.hcm_scorecard_ids.filtered(lambda c: c.state == 'submitted')
            applicant.hcm_card_count = len(cards)
            applicant.hcm_score = sum(cards.mapped('score')) / len(cards) if cards else 0.0

    @api.depends('hcm_state', 'hcm_offer_answer', 'hcm_start_date', 'salary_proposed', 'job_id', 'department_id', 'partner_name')
    def _compute_hcm_missing(self):
        _ = self.env._
        for applicant in self:
            needs = [(applicant.partner_name, _('nama')), (applicant.job_id, _('jabatan')), (applicant.department_id, _('departemen')), (applicant.salary_proposed, _('gaji yang ditawarkan')),
                     (applicant.hcm_start_date, _('tanggal mulai bekerja')), (applicant.hcm_offer_answer == 'accepted', _('jawaban pelamar'))]
            applicant.hcm_missing = ', '.join(label for ready, label in needs if not ready) if applicant.hcm_state == 'offering' else False

    # ------------------------------------------------------------------ perpindahan tahap
    @api.model_create_multi
    def create(self, vals_list):
        applicants = super().create(vals_list)
        if applicants.stage_id.filtered(lambda s: s.hcm_kind == 'hired' or s.hired_stage):
            raise UserError(self.env._('Lamaran baru tidak bisa langsung berstatus Diterima.'))
        return applicants

    def write(self, vals):
        if vals.get('stage_id'):
            self._check_move(self.env['hr.recruitment.stage'].browse(vals['stage_id']))
        return super().write(vals)

    def _check_move(self, stage):
        _ = self.env._
        for applicant in self.filtered(lambda a: a.stage_id and a.stage_id != stage):
            if applicant.employee_id:
                raise UserError(_('%s sudah menjadi karyawan, jadi tahapnya tidak berubah lagi.', applicant.partner_name))
            if stage.hcm_kind == 'hired' or stage.hired_stage:
                raise UserError(_('Untuk menerima %s, klik “Terima sebagai Karyawan” di tahap Penawaran.', applicant.partner_name))
            if applicant.refuse_reason_id and stage.hcm_kind not in ('applied', False):
                raise UserError(_('Lamaran yang sudah ditutup dibuka kembali dari tahap pertama.'))
            need = self.env['hcm.policy']._for(applicant.company_id or self.env.company).recruit_min_cards
            if stage.hcm_kind == 'offering' and applicant.hcm_card_count < need:
                raise UserError(_('Penawaran perlu %(need)s lembar wawancara yang terkirim. Sekarang %(have)s.', need=need, have=applicant.hcm_card_count))

    # ------------------------------------------------------------------ tombol
    def action_hcm_score(self):
        self.ensure_one()
        kind = 'technical_test' if self.stage_id.hcm_kind == 'technical_test' else 'interview'
        card = self.env['hcm.interview.scorecard']._for_me(self, kind)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Lembar Wawancara'), 'res_model': 'hcm.interview.scorecard', 'res_id': card.id, 'view_mode': 'form'}

    def create_employee_from_applicant(self):
        """Satu-satunya jalan menjadi karyawan. Diulang berapa kali pun, karyawannya tetap satu."""
        self.ensure_one()
        _ = self.env._
        if not self.env.user.has_group('hr.group_hr_user'):
            raise AccessError(_('Karyawan baru dibuat oleh bagian SDM.'))
        self.lock_for_update()
        self.invalidate_recordset(['employee_id', 'stage_id'])
        if self.employee_id:
            return self.action_open_employee()
        if self.hcm_state != 'offering':
            raise UserError(_('Pindahkan ke tahap Penawaran dulu.'))
        if self.sudo().hcm_missing:
            raise UserError(_('Lengkapi dulu: %s.', self.sudo().hcm_missing))
        stage = self.env['hr.recruitment.stage'].search([('hired_stage', '=', True), '|', ('job_ids', '=', False), ('job_ids', 'in', self.job_id.ids)], limit=1)
        if not stage:
            raise guide_error(self.env, _('Belum ada tahap Diterima. Tambahkan di daftar tahap perekrutan.'),
                              'hr_recruitment.hr_recruitment_stage_act', _('Buka Tahap Perekrutan'))
        super(HrApplicant, self).write({'stage_id': stage.id})
        action = super().create_employee_from_applicant()
        employee = self.env['hr.employee'].browse(action['res_id'])
        if self.employee_id != employee:
            self.employee_id = employee
        salary = self.sudo().salary_proposed
        employee.sudo().version_id.wage = salary
        policy = self.env['hcm.policy']._for(employee.company_id)
        vals = {'parent_id': employee._hcm_department_head().id}
        if policy.hire_contract:
            vals['contract_date_start'] = self.hcm_start_date       # tanggal yang sudah disetujui pelamar
        employee.write(vals)
        start = max(self.hcm_start_date, fields.Date.context_today(self))
        onboarding = self.env['hcm.onboarding']._ensure(employee)
        onboarding.write({'date_start': start, 'date_due': start + timedelta(days=policy.onboarding_days)})
        missing = employee.hcm_pay_missing
        onboarding.message_post(body=_('Dari lamaran %(who)s. Mulai bekerja %(day)s.', who=self.partner_name, day=self.hcm_start_date.strftime('%d/%m/%Y'))
                                + (' ' + _('Sebelum gaji pertamanya, lengkapi: %s.', missing) if missing else ''))
        return {'type': 'ir.actions.act_window', 'name': _('Masuk Kerja'), 'res_model': 'hcm.onboarding', 'res_id': onboarding.id, 'view_mode': 'form'}

    def action_hcm_read_cv(self):
        self.ensure_one()
        return self.env['hcm.ai.draft']._start('cv', self)
