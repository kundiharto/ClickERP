from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

STATES = [('draft', 'Draft'), ('pending', 'Sedang Berlangsung'), ('done', 'Selesai')]

# kolom yang boleh diubah karyawan sendiri / penilai (bukan petugas appraisal)
EMPLOYEE_FIELDS = {'employee_feedback', 'employee_feedback_published'}
APPRAISER_FIELDS = {
    'manager_feedback', 'manager_feedback_published', 'note_id', 'private_note', 'skill_ids', 'date_close', 'manager_ids',
}


class Appraisal(models.Model):
    _name = 'hr.appraisal'
    _description = 'Appraisal'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_close desc, id desc'

    name = fields.Char(compute='_compute_name', store=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, tracking=True)
    company_id = fields.Many2one('res.company', related='employee_id.company_id', store=True)
    department_id = fields.Many2one('hr.department', 'Departemen', related='employee_id.department_id', store=True)
    job_id = fields.Many2one('hr.job', 'Pekerjaan', related='employee_id.job_id', store=True)
    manager_ids = fields.Many2many('hr.employee', 'hr_appraisal_manager_rel', 'appraisal_id', 'manager_id',
                                   string='Penilai', compute='_compute_manager_ids', store=True, readonly=False, tracking=True)
    employee_user_id = fields.Many2one('res.users', related='employee_id.user_id', store=True)
    state = fields.Selection(STATES, 'Status', default='draft', required=True, tracking=True, index=True, copy=False)
    date_close = fields.Date('Tanggal Appraisal', required=True, tracking=True,
                             default=lambda s: fields.Date.context_today(s) + relativedelta(months=1))
    template_id = fields.Many2one('hr.appraisal.template', 'Templat', compute='_compute_template', store=True, readonly=False,
                                  domain="['|', ('department_id', '=', False), ('department_id', '=', department_id)]")
    employee_feedback = fields.Html('Umpan Balik Karyawan')
    manager_feedback = fields.Html('Umpan Balik Manajer')
    employee_feedback_published = fields.Boolean('Dibagikan ke Penilai', copy=False)
    manager_feedback_published = fields.Boolean('Dibagikan ke Karyawan', copy=False)
    note_id = fields.Many2one('hr.appraisal.note', 'Rating Akhir', copy=False, tracking=True)
    private_note = fields.Text('Catatan Pribadi', copy=False)
    # grup ditulis eksplisit agar tidak mewarisi batas SDM: karyawan dan penilai tetap melihatnya di appraisal mereka
    next_appraisal_date = fields.Date(related='employee_id.next_appraisal_date', string='Tanggal Appraisal Berikutnya',
                                      groups='base.group_user')
    skill_ids = fields.One2many('hr.appraisal.skill', 'appraisal_id', 'Keterampilan')
    feedback_ids = fields.One2many('survey.user_input', 'appraisal_id', 'Umpan Balik 360')
    feedback_total = fields.Integer(compute='_compute_feedback_counts')
    feedback_done = fields.Integer(compute='_compute_feedback_counts')
    goal_count = fields.Integer(compute='_compute_goal_count')
    can_edit_employee = fields.Boolean(compute='_compute_viewer')
    can_edit_manager = fields.Boolean(compute='_compute_viewer')
    is_officer = fields.Boolean(compute='_compute_viewer')
    is_employee_view = fields.Boolean(compute='_compute_viewer')
    is_360 = fields.Boolean(compute='_compute_is_360')

    # ---------- komputasi ----------
    @api.depends('employee_id', 'date_close')
    def _compute_name(self):
        for a in self:
            a.name = self.env._('Appraisal %(e)s (%(d)s)', e=a.employee_id.name or '', d=a.date_close or '')

    @api.depends('employee_id')
    def _compute_manager_ids(self):
        for a in self:
            if not a.manager_ids:
                a.manager_ids = a.employee_id.sudo().parent_id

    @api.depends('employee_id', 'department_id')
    def _compute_template(self):
        Template = self.env['hr.appraisal.template']
        for a in self:
            if a.state == 'draft' and not a.template_id:
                # yang paling khusus menang: departemen, lalu perusahaan, lalu urutan
                a.template_id = Template.search([
                    '|', ('department_id', '=', False), ('department_id', '=', a.department_id.id),
                    '|', ('company_id', '=', False), ('company_id', '=', a.company_id.id)]).sorted(lambda t: (not t.department_id, not t.company_id))[:1]

    @api.depends('feedback_ids.state')
    def _compute_feedback_counts(self):
        for a in self:
            a.feedback_total = len(a.feedback_ids)
            a.feedback_done = len(a.feedback_ids.filtered(lambda f: f.state == 'done'))

    def _compute_goal_count(self):
        data = dict(self.env['hr.appraisal.goal']._read_group([('employee_id', 'in', self.employee_id.ids)], ['employee_id'], ['__count']))
        for a in self:
            a.goal_count = data.get(a.employee_id, 0)

    def _compute_is_360(self):
        for a in self:
            a.is_360 = a.company_id.sudo().appraisal_360

    @api.depends_context('uid')
    def _compute_viewer(self):
        officer = self.env.user.has_group('clickerp_appraisals.group_appraisal_user')
        for a in self:
            sa = a.sudo()
            is_emp = sa.employee_id.user_id == self.env.user
            is_mgr = self.env.user in sa.manager_ids.user_id or self.env.user == sa.employee_id.parent_id.user_id
            a.is_officer = officer
            a.is_employee_view = is_emp and not officer and not is_mgr
            a.can_edit_employee = a.state != 'done' and (officer or is_emp)
            a.can_edit_manager = a.state != 'done' and (officer or is_mgr)

    # ---------- hak akses & visibilitas ----------
    def _viewer_role(self):
        self.ensure_one()
        user = self.env.user
        if self.env.su or user.has_group('clickerp_appraisals.group_appraisal_user'):
            return 'officer'
        sa = self.sudo()
        if user in sa.manager_ids.user_id or user == sa.employee_id.parent_id.user_id:
            return 'appraiser'
        if user == sa.employee_id.user_id:
            return 'employee'
        return 'other'

    def _read_format(self, fnames, load='_classic_read'):
        res = super()._read_format(fnames, load)
        if self.env.su:
            return res
        by_id = {a.id: a for a in self}
        for rec in res:
            appraisal = by_id.get(rec.get('id'))
            if not appraisal:
                continue
            role = appraisal._viewer_role()
            if role == 'employee':
                if 'note_id' in rec:
                    rec['note_id'] = False
                if 'private_note' in rec:
                    rec['private_note'] = False
                if 'manager_feedback' in rec and not appraisal.manager_feedback_published:
                    rec['manager_feedback'] = False
            elif role == 'appraiser':
                if 'employee_feedback' in rec and not appraisal.employee_feedback_published:
                    rec['employee_feedback'] = False
        return res

    def write(self, vals):
        if not self.env.su and not self.env.context.get('appraisal_force'):
            officer = self.env.user.has_group('clickerp_appraisals.group_appraisal_user')
            for a in self:
                if a.state == 'done' and set(vals) - {'state'}:
                    if not officer:
                        raise UserError(self.env._('Appraisal sudah selesai dan terkunci. Buka kembali untuk mengubahnya.'))
                if not officer:
                    role = a._viewer_role()
                    allowed = EMPLOYEE_FIELDS if role == 'employee' else APPRAISER_FIELDS if role == 'appraiser' else set()
                    extra = set(vals) - allowed - {'state'}
                    if extra:
                        raise AccessError(self.env._('Anda tidak berhak mengubah kolom: %s', ', '.join(sorted(extra))))
        return super().write(vals)

    # ---------- siklus ----------
    def _default_feedback(self):
        for a in self:
            t = a.template_id
            vals = {}
            if not a.employee_feedback:
                vals['employee_feedback'] = t.employee_feedback_template or self._default_employee_text()
            if not a.manager_feedback:
                vals['manager_feedback'] = t.manager_feedback_template or self._default_manager_text()
            if vals:
                a.with_context(appraisal_force=True).write(vals)

    @api.model
    def _default_employee_text(self):
        return ('<h4>Pekerjaan saya</h4><p><br></p><h4>Masa depan saya</h4><p><br></p><h4>Perasaan saya</h4><p><br></p>')

    @api.model
    def _default_manager_text(self):
        return ('<h4>Umpan Balik</h4><p><br></p><h4>Evaluasi</h4><p><br></p><h4>Perbaikan</h4><p><br></p>')

    def _snapshot_skills(self):
        Skill = self.env['hr.appraisal.skill']
        for a in self:
            if a.skill_ids:
                continue
            emp_skills = a.employee_id.employee_skill_ids
            job_skills = a.job_id.job_skill_ids if 'job_skill_ids' in a.job_id._fields else self.env['hr.job.skill']
            vals = []
            seen = set()
            for es in emp_skills:
                target = job_skills.filtered(lambda j: j.skill_id == es.skill_id)[:1]
                vals.append({'appraisal_id': a.id, 'skill_type_id': es.skill_type_id.id, 'skill_id': es.skill_id.id,
                             'level_id': es.skill_level_id.id, 'original_level_id': es.skill_level_id.id,
                             'target_level_id': target.skill_level_id.id if target else False})
                seen.add(es.skill_id.id)
            for js in job_skills:
                if js.skill_id.id not in seen:
                    vals.append({'appraisal_id': a.id, 'skill_type_id': js.skill_type_id.id, 'skill_id': js.skill_id.id,
                                 'level_id': False, 'original_level_id': False, 'target_level_id': js.skill_level_id.id})
            if vals:
                Skill.create(vals)

    def action_confirm(self):
        skipped = self.filtered(lambda a: a.state != 'draft')
        for a in self - skipped:
            a._default_feedback()
            a._snapshot_skills()
            a.with_context(appraisal_force=True).state = 'pending'
            partners = a.employee_id.work_contact_id | a.manager_ids.user_id.partner_id
            a.message_subscribe(partner_ids=partners.ids)
            a.message_post(body=self.env._('Appraisal dikonfirmasi. Tanggal appraisal: %s.', a.date_close),
                           partner_ids=partners.ids, subtype_xmlid='mail.mt_comment')
            for mgr in a.manager_ids.user_id:
                a.activity_schedule('mail.mail_activity_data_todo', date_deadline=a.date_close, user_id=mgr.id,
                                    summary=self.env._('Isi umpan balik manajer untuk %s', a.employee_id.name))
        return self._notify_skipped(skipped, self.env._('Hanya appraisal berstatus Draft yang bisa dikonfirmasi.'))

    def action_done(self):
        skipped = self.filtered(lambda a: a.state == 'done')
        if skipped and len(skipped) == len(self) and len(self) == 1:
            raise UserError(self.env._('Appraisal sudah selesai.'))
        for a in self - skipped:
            if a.state == 'draft':
                a._default_feedback()
                a._snapshot_skills()
            a._apply_skills()
            a.with_context(appraisal_force=True).write({'state': 'done'})
            a.activity_ids.action_feedback()
            a.message_post(body=self.env._('Appraisal selesai.'))
        self.employee_id.sudo()._compute_next_appraisal_date()   # penilai bukan petugas SDM
        return self._notify_skipped(skipped, self.env._('Sebagian appraisal sudah selesai dan dilewati.')) \
            if len(self) > 1 else True

    def action_reopen(self):
        for a in self.filtered(lambda a: a.state == 'done'):
            a.with_context(appraisal_force=True).state = 'pending'
        self.employee_id.sudo()._compute_next_appraisal_date()   # penilai bukan petugas SDM
        return True

    def action_reset(self):
        skipped = self.filtered(lambda a: a.state == 'done')
        for a in self - skipped:
            a.with_context(appraisal_force=True).write({
                'state': 'draft', 'note_id': False,
                'employee_feedback': a.template_id.employee_feedback_template or self._default_employee_text(),
                'manager_feedback': a.template_id.manager_feedback_template or self._default_manager_text(),
                'employee_feedback_published': False, 'manager_feedback_published': False,
            })
        return self._notify_skipped(skipped, self.env._('Appraisal yang sudah selesai tidak bisa direset; buka kembali dulu.')) \
            if len(self) > 1 else True

    def _notify_skipped(self, skipped, message):
        if skipped and len(self) > 1:
            return {'type': 'ir.actions.client', 'tag': 'display_notification',
                    'params': {'message': message, 'type': 'warning', 'sticky': False}}
        if skipped and len(self) == 1:
            raise UserError(message)
        return True

    def _apply_skills(self):
        for a in self:
            # penilai tidak punya hak menulis keterampilan karyawan; hanya peran itu yang dinaikkan haknya di sini
            employee = a.employee_id.sudo() if a._viewer_role() == 'appraiser' else a.employee_id
            for line in a.skill_ids.filtered(lambda l: l.level_id != l.original_level_id and l.level_id):
                emp_skill = employee.employee_skill_ids.filtered(lambda e: e.skill_id == line.skill_id)[:1]
                if emp_skill:
                    emp_skill.skill_level_id = line.level_id
                else:
                    employee.env['hr.employee.skill'].create({
                        'employee_id': employee.id, 'skill_type_id': line.skill_type_id.id,
                        'skill_id': line.skill_id.id, 'skill_level_id': line.level_id.id})
                a.message_post(body=self.env._('Keterampilan %(s)s diperbarui: %(o)s → %(n)s',
                                               s=line.skill_id.name, o=line.original_level_id.name or '-', n=line.level_id.name))
                line.original_level_id = line.level_id

    # ---------- tombol lain ----------
    def action_publish_employee(self):
        self.write({'employee_feedback_published': True})

    def action_publish_manager(self):
        self.write({'manager_feedback_published': True})

    def action_send_by_email(self):
        partners = self.employee_id.work_contact_id
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kirim Melalui Email'), 'res_model': 'mail.compose.message', 'view_mode': 'form', 'target': 'new',
                'context': {'default_model': 'hr.appraisal', 'default_res_ids': self.ids,
                            'default_partner_ids': partners.ids, 'default_composition_mode': 'comment' if len(self) == 1 else 'mass_mail',
                            'default_subject': self.env._('Appraisal Anda')}}

    def action_schedule_meeting(self):
        self.ensure_one()
        partners = self.employee_id.work_contact_id | self.manager_ids.user_id.partner_id | self.env.user.partner_id
        start = fields.Datetime.to_datetime(self.date_close).replace(hour=9)
        return {'type': 'ir.actions.act_window', 'res_model': 'calendar.event', 'view_mode': 'form', 'target': 'current',
                'context': {'default_name': self.env._('Appraisal (%s)', self.employee_id.name),
                            'default_partner_ids': partners.ids, 'default_start': start,
                            'default_stop': start + relativedelta(hours=1),
                            'default_res_model': 'hr.appraisal', 'default_res_id': self.id}}

    def action_open_goals(self):
        self.ensure_one()
        return self.employee_id.action_open_goals()

    def action_view_feedback(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Umpan Balik 360'), 'res_model': 'survey.user_input',
                'view_mode': 'list,form', 'domain': [('appraisal_id', '=', self.id)],
                'context': {'default_appraisal_id': self.id}}

    # ---------- siklus otomatis ----------
    @api.model
    def _cron_create_appraisals(self):
        today = fields.Date.context_today(self)
        companies = self.env['res.company'].search([('appraisal_auto', '=', True)])
        employees = self.env['hr.employee'].search([
            ('company_id', 'in', companies.ids), ('next_appraisal_date', '!=', False), ('next_appraisal_date', '<=', today)])
        created = self
        for emp in employees:
            if emp.appraisal_ids.filtered(lambda a: a.state in ('draft', 'pending')):
                continue
            appraisal = self.create({
                'employee_id': emp.id, 'date_close': emp.next_appraisal_date + relativedelta(days=8),
                'manager_ids': [(6, 0, emp.parent_id.ids)],
            })
            appraisal.action_confirm()
            created |= appraisal
        return created


class AppraisalSkill(models.Model):
    _name = 'hr.appraisal.skill'
    _description = 'Keterampilan pada Appraisal'
    _order = 'skill_type_id, skill_id'

    appraisal_id = fields.Many2one('hr.appraisal', required=True, ondelete='cascade', index=True)
    skill_type_id = fields.Many2one('hr.skill.type', 'Tipe')
    skill_id = fields.Many2one('hr.skill', 'Keterampilan', required=True)
    level_id = fields.Many2one('hr.skill.level', 'Saat Ini', domain="[('skill_type_id', '=', skill_type_id)]")
    original_level_id = fields.Many2one('hr.skill.level', 'Level Awal')
    target_level_id = fields.Many2one('hr.skill.level', 'Target Pekerjaan')
    justification = fields.Char('Justifikasi')
    goal_id = fields.Many2one('hr.appraisal.goal', 'Sasaran Saat Ini')
    met = fields.Selection([('met', 'Terpenuhi'), ('low', 'Kurang'), ('none', 'Tanpa Target')], compute='_compute_met')

    @api.depends('level_id', 'target_level_id')
    def _compute_met(self):
        for s in self:
            if not s.target_level_id:
                s.met = 'none'
            elif s.level_id and s.level_id.level_progress >= s.target_level_id.level_progress:
                s.met = 'met'
            else:
                s.met = 'low'

    def action_recommend_goal(self):
        for s in self:
            target = s.target_level_id.name or ''
            goal = self.env['hr.appraisal.goal'].create({
                'name': self.env._('Tingkatkan %(s)s ke %(t)s', s=s.skill_id.name, t=target),
                'employee_id': s.appraisal_id.employee_id.id,
                'manager_id': s.appraisal_id.employee_id.parent_id.id,
                'deadline': fields.Date.context_today(self) + relativedelta(months=3),
            })
            s.goal_id = goal
        return True
