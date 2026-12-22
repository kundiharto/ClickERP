from dateutil.relativedelta import relativedelta
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError


class AppraisalCampaign(models.TransientModel):
    _name = 'hr.appraisal.campaign'
    _description = 'Kampanye Appraisal'

    employee_ids = fields.Many2many('hr.employee', string='Karyawan', help='Kosong = semua karyawan yang bisa Anda nilai.')
    manager_mode = fields.Selection([('employee_manager', 'Manajer Karyawan'), ('other', 'Lainnya')],
                                    'Manajer', default='employee_manager', required=True)
    manager_id = fields.Many2one('hr.employee', 'Penilai')
    template_id = fields.Many2one('hr.appraisal.template', 'Templat Appraisal', required=True,
                                  default=lambda s: s.env['hr.appraisal.template'].search([], limit=1))
    date_close = fields.Date('Tanggal Appraisal', required=True,
                             default=lambda s: fields.Date.context_today(s) + relativedelta(months=1))
    warning = fields.Text(compute='_compute_warning')

    def _target_employees(self):
        self.ensure_one()
        if self.employee_ids:
            return self.employee_ids
        domain = [('company_id', 'in', self.env.companies.ids)]
        if not self.env.user.has_group('clickerp_appraisals.group_appraisal_manager'):
            domain.append(('parent_id.user_id', '=', self.env.uid))
        return self.env['hr.employee'].search(domain)

    @api.depends('employee_ids', 'manager_mode', 'manager_id', 'date_close')
    def _compute_warning(self):
        for w in self:
            lines = []
            for emp in w._target_employees():
                managers = emp.parent_id if w.manager_mode == 'employee_manager' else w.manager_id
                if not managers:
                    lines.append(self.env._('%s tidak punya manajer.', emp.name))
                    continue
                dup = emp.appraisal_ids.filtered(lambda a: a.date_close == w.date_close and a.manager_ids == managers and a.state != 'done')
                if dup:
                    lines.append(self.env._('%s sudah punya appraisal pada tanggal ini; akan dipakai ulang.', emp.name))
            w.warning = '\n'.join(lines)

    def action_schedule(self):
        self.ensure_one()
        employees = self._target_employees()
        if not employees:
            raise UserError(self.env._('Tidak ada karyawan yang bisa dijadwalkan.'))
        Appraisal = self.env['hr.appraisal']
        result = Appraisal
        for emp in employees:
            managers = emp.parent_id if self.manager_mode == 'employee_manager' else self.manager_id
            existing = emp.appraisal_ids.filtered(lambda a: a.date_close == self.date_close and a.manager_ids == managers and a.state != 'done')
            if existing:
                result |= existing[:1]
                continue
            result |= Appraisal.create({
                'employee_id': emp.id, 'date_close': self.date_close, 'template_id': self.template_id.id,
                'manager_ids': [(6, 0, managers.ids)]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Appraisal'), 'res_model': 'hr.appraisal',
                'view_mode': 'kanban,list,form', 'domain': [('id', 'in', result.ids)]}


class AppraisalFeedbackWizard(models.TransientModel):
    _name = 'hr.appraisal.feedback.wizard'
    _description = 'Minta Umpan Balik 360'

    appraisal_id = fields.Many2one('hr.appraisal', required=True)
    survey_id = fields.Many2one('survey.survey', 'Templat Survei', required=True)
    deadline = fields.Date('Tenggat Jawaban')
    partner_ids = fields.Many2many('res.partner', string='Penerima', required=True)
    subject = fields.Char('Subjek', required=True)
    body = fields.Text('Komentar tambahan')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        appraisal = self.env['hr.appraisal'].browse(res.get('appraisal_id') or self.env.context.get('default_appraisal_id'))
        if appraisal:
            survey = appraisal.template_id.survey_id or self.env['survey.survey'].search([], limit=1)
            res.update(survey_id=survey.id, deadline=appraisal.date_close,
                       subject=self.env._('Mohon umpan balik untuk %s', appraisal.employee_id.name),
                       partner_ids=[(6, 0, self._default_recipients(appraisal).ids)])
        return res

    @api.model
    def _default_recipients(self, appraisal, limit=10):
        """Usulan penerima: bawahan langsung dan rekan satu atasan yang punya akun. Bisa diubah sebelum dikirim."""
        emp = appraisal.employee_id
        Emp = self.env['hr.employee'].sudo()
        people = Emp.search([('parent_id', '=', emp.id)], limit=limit)
        if emp.sudo().parent_id:
            people |= Emp.search([('parent_id', '=', emp.sudo().parent_id.id), ('id', '!=', emp.id)], limit=limit)
        people = people.filtered(lambda e: e.user_id and e.company_id == emp.sudo().company_id)[:limit]
        return people.user_id.partner_id.sudo(False)

    @api.model
    def _notify(self, answer):
        appraisal = answer.appraisal_id
        url = answer.get_start_url()
        base = answer.get_base_url()
        body = Markup('<p>%s</p><p>%s</p><p><a href="%s%s">%s</a></p>') % (
            self.env._('Anda diminta memberi umpan balik 360° untuk %s.', appraisal.employee_id.name),
            self.env._('Tenggat: %s', answer.deadline.date() if answer.deadline else '-'),
            base, url, self.env._('Isi survei'))
        appraisal.message_notify(partner_ids=answer.partner_id.ids, subject=self.env._('Permintaan umpan balik 360°'),
                                 body=body, email_layout_xmlid='mail.mail_notification_light')

    def action_send(self):
        self.ensure_one()
        if self.appraisal_id.state == 'draft':
            raise UserError(self.env._('Konfirmasi appraisal terlebih dahulu sebelum meminta umpan balik.'))
        if not self.appraisal_id.company_id.sudo().appraisal_360:
            raise UserError(self.env._('Aktifkan Umpan Balik 360 di Konfigurasi ▸ Pengaturan.'))
        survey = self.survey_id.sudo()
        limit = self.deadline or self.appraisal_id.date_close
        deadline = fields.Datetime.to_datetime(limit) + relativedelta(hours=23, minutes=59) if limit else False
        answers = self.env['survey.user_input'].sudo()
        for partner in self.partner_ids:
            answers |= survey._create_answer(
                partner=partner, check_attempts=False, deadline=deadline,
                invite_token=self.env['survey.user_input']._generate_invite_token(), appraisal_id=self.appraisal_id.id)
        for answer in answers:
            self._notify(answer)
        self.appraisal_id.message_post(body=self.env._('Umpan balik 360° diminta dari: %s', ', '.join(self.partner_ids.mapped('name'))))
        return True


class AppraisalGoalAssign(models.TransientModel):
    _name = 'hr.appraisal.goal.assign'
    _description = 'Tetapkan Sasaran dari Perpustakaan'

    template_ids = fields.Many2many('hr.appraisal.goal.template', string='Templat Sasaran', required=True)
    employee_ids = fields.Many2many('hr.employee', string='Karyawan', required=True)

    def action_assign(self):
        self.ensure_one()
        goals = self.template_ids._assign_to(self.employee_ids)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Sasaran'), 'res_model': 'hr.appraisal.goal',
                'view_mode': 'list,form', 'domain': [('id', 'in', goals.ids)]}
