from dateutil.relativedelta import relativedelta
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error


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
    substitute_id = fields.Many2one('hr.employee', 'Penilai Pengganti', domain="[('user_id', '!=', False)]", help='Menilai karyawan yang tidak punya atasan, atau yang atasannya belum punya akun.')
    needs_substitute = fields.Boolean(compute='_compute_needs_substitute')
    warning = fields.Text(compute='_compute_warning')

    def _target_employees(self):
        self.ensure_one()
        if self.employee_ids:
            return self.employee_ids
        domain = [('company_id', 'in', self.env.companies.ids)]
        if not self.env.user.has_group('clickerp_appraisals.group_appraisal_manager'):
            domain.append(('parent_id.user_id', '=', self.env.uid))
        return self.env['hr.employee'].search(domain)

    # ---------- siapa yang menilai ----------
    @staticmethod
    def _can_judge(person, company):
        user = person.user_id
        return bool(person.active and user.active and not user.share and company in user.company_ids)

    def _bosses(self, emp):
        """Atasan dari yang terdekat ke atas yang bisa membuka penilaiannya; aturannya sama dengan penyetuju (`_superiors` di Persetujuan)."""
        found, seen, company = emp.browse(), emp, emp.company_id
        while emp.parent_id and emp.parent_id not in seen:
            emp = emp.parent_id
            seen |= emp
            if self._can_judge(emp, company):
                found |= emp
        return found

    def _appraiser_for(self, emp):
        """Penilai untuk satu karyawan, kosong bila belum ada. Penilai pilihan yang ikut dinilai digantikan atasannya; tanpa atasan, ia menilai sendiri."""
        self.ensure_one()
        emp = emp.sudo()
        if self.manager_mode == 'employee_manager' and (boss := self._bosses(emp)[:1]):
            return boss
        chosen = (self.manager_id if self.manager_mode == 'other' else self.substitute_id).sudo()
        if chosen == emp:
            chosen = self._bosses(emp)[:1] or chosen
        return chosen if self._can_judge(chosen, emp.company_id) else chosen.browse()

    @api.depends('employee_ids', 'manager_mode', 'manager_id')
    def _compute_needs_substitute(self):
        for w in self:
            w.needs_substitute = w.manager_mode == 'employee_manager' and any(not w._bosses(emp.sudo()) for emp in w._target_employees())

    @api.depends('employee_ids', 'manager_mode', 'manager_id', 'substitute_id', 'date_close')
    def _compute_warning(self):
        for w in self:
            lines = []
            for emp in w._target_employees():
                managers = emp.parent_id if w.manager_mode == 'employee_manager' else w.manager_id
                judge = w._appraiser_for(emp)
                if not managers and not judge:
                    lines.append(self.env._('%s tidak punya manajer.', emp.name))
                    continue
                if not judge:
                    lines.append(self.env._('%s belum punya penilai yang memiliki akun.', emp.name))
                elif managers and judge != managers:
                    lines.append(self.env._('%(who)s akan dinilai %(judge)s, karena %(boss)s tidak bisa menilainya.', who=emp.name, judge=judge.name, boss=managers.sudo().name))
                dup = emp.appraisal_ids.filtered(lambda a: a.date_close == w.date_close and a.manager_ids == (managers or judge) and a.state != 'done')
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
            managers = emp.parent_id or self.substitute_id if self.manager_mode == 'employee_manager' else self.manager_id
            existing = emp.appraisal_ids.filtered(lambda a: a.date_close == self.date_close and a.manager_ids == managers and a.state != 'done')
            if existing:
                result |= existing[:1]
                continue
            result |= Appraisal.create({
                'employee_id': emp.id, 'date_close': self.date_close, 'template_id': self.template_id.id,
                'manager_ids': [(6, 0, managers.ids)]})
        return self._open_result(result)

    def _open_result(self, result):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Appraisal'), 'res_model': 'hr.appraisal',
                'view_mode': 'kanban,list,form', 'domain': [('id', 'in', result.ids)]}

    def action_schedule_notify(self):
        """Langsung dikonfirmasi: karyawan dikabari dan penilainya mendapat tugas. Draf pada tanggal yang sama dilanjutkan, tidak digandakan."""
        self.ensure_one()
        employees = self._target_employees()
        if not employees:
            raise UserError(self.env._('Tidak ada karyawan yang bisa dijadwalkan.'))
        judges = {emp: self._appraiser_for(emp) for emp in employees}
        if missing := [emp.name for emp, judge in judges.items() if not judge]:
            names = ', '.join(missing[:20]) + (self.env._(' dan %s lainnya', len(missing) - 20) if len(missing) > 20 else '')
            if self.manager_mode == 'other':
                raise UserError(self.env._('Penilai “%(judge)s” belum punya akun, jadi tidak bisa menilai %(names)s. Pilih penilai lain.', judge=self.manager_id.name or '-', names=names))
            raise UserError(self.env._('Belum ada penilainya: %s. Pilih “Penilai Pengganti” yang sudah punya akun, atau keluarkan mereka dari daftar Karyawan.', names))
        Appraisal = self.env['hr.appraisal']
        result = Appraisal
        for emp, judge in judges.items():
            same_day = emp.appraisal_ids.filtered(lambda a: a.date_close == self.date_close and a.state != 'done')
            found = same_day.filtered(lambda a: a.manager_ids == judge)[:1]
            if not found:       # draf yang penilainya kosong atau tidak bisa membukanya; pilihan orang yang sudah benar tidak diganti
                found = same_day.filtered(lambda a: a.state == 'draft' and not any(self._can_judge(m, a.company_id) for m in a.manager_ids.sudo()))[:1]
                found.manager_ids = [(6, 0, judge.ids)]
            result |= found or Appraisal.create({'employee_id': emp.id, 'date_close': self.date_close, 'template_id': self.template_id.id, 'manager_ids': [(6, 0, judge.ids)]})
        result.filtered(lambda a: a.state == 'draft').action_confirm()
        return self._open_result(result)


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
            raise guide_error(self.env, self.env._('Aktifkan Umpan Balik 360 di Appraisal ▸ Konfigurasi ▸ Pengaturan.'),
                              'clickerp_appraisals.action_settings', self.env._('Buka Pengaturan Appraisal'))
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
