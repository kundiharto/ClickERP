from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    appraisal_plan_first = fields.Integer('Penilaian Pertama (bulan setelah mulai)', default=6)
    appraisal_plan_second = fields.Integer('Penilaian Kedua (bulan kemudian)', default=6)
    appraisal_plan_every = fields.Integer('Selanjutnya setiap (bulan)', default=12)
    appraisal_auto = fields.Boolean('Otomatisasi Appraisal', default=True)
    appraisal_360 = fields.Boolean('Umpan Balik 360', default=False)


class AppraisalNote(models.Model):
    _name = 'hr.appraisal.note'
    _description = 'Skala Evaluasi'
    _order = 'sequence, id'

    name = fields.Char('Rating', required=True, translate=True)
    sequence = fields.Integer('Urutan', default=10)
    color = fields.Integer('Warna')


class AppraisalTemplate(models.Model):
    _name = 'hr.appraisal.template'
    _description = 'Templat Appraisal'
    _order = 'sequence, id'

    name = fields.Char('Nama Singkat', required=True)
    sequence = fields.Integer('Urutan', default=10)
    company_id = fields.Many2one('res.company', 'Perusahaan', help='Kosong = semua perusahaan.')
    department_id = fields.Many2one('hr.department', 'Departemen', help='Kosong = semua departemen.')
    survey_id = fields.Many2one('survey.survey', 'Survei Umpan Balik 360', help='Kosong = boleh memilih survei apa pun.')
    employee_feedback_template = fields.Html('Umpan Balik Karyawan', translate=True)
    manager_feedback_template = fields.Html('Umpan Balik Manajer', translate=True)


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    appraisal_ids = fields.One2many('hr.appraisal', 'employee_id', 'Appraisal')
    appraisal_count = fields.Integer(compute='_compute_appraisal_count')
    # bukan `goal_ids`: nama itu milik hr_gamification (gamification.goal)
    appraisal_goal_ids = fields.One2many('hr.appraisal.goal', 'employee_id', 'Sasaran')
    goal_count = fields.Integer(compute='_compute_goal_count')
    # tidak ada di hr.employee.public, jadi wajib dibatasi grup: tanpa itu ikut prefetch dan menolak karyawan biasa
    next_appraisal_date = fields.Date('Tanggal Appraisal Berikutnya', compute='_compute_next_appraisal_date',
                                      store=True, readonly=False, copy=False, groups='hr.group_hr_user')

    @api.depends('appraisal_ids')
    def _compute_appraisal_count(self):
        data = dict(self.env['hr.appraisal']._read_group([('employee_id', 'in', self.ids)], ['employee_id'], ['__count']))
        for emp in self:
            emp.appraisal_count = data.get(emp, 0)

    @api.depends('appraisal_goal_ids')
    def _compute_goal_count(self):
        data = dict(self.env['hr.appraisal.goal']._read_group([('employee_id', 'in', self.ids)], ['employee_id'], ['__count']))
        for emp in self:
            emp.goal_count = data.get(emp, 0)

    @api.depends('appraisal_ids.state', 'appraisal_ids.date_close', 'company_id.appraisal_plan_first',
                 'company_id.appraisal_plan_second', 'company_id.appraisal_plan_every', 'first_contract_date')
    def _compute_next_appraisal_date(self):
        for emp in self:
            company = emp.company_id
            if not emp.active or emp.appraisal_ids.filtered(lambda a: a.state in ('draft', 'pending')):
                emp.next_appraisal_date = False
                continue
            done = emp.appraisal_ids.filtered(lambda a: a.state == 'done').sorted('date_close')
            start = emp.sudo().first_contract_date or (emp.create_date and emp.create_date.date()) or fields.Date.context_today(emp)
            if not done:
                emp.next_appraisal_date = start + relativedelta(months=company.appraisal_plan_first or 6)
            elif len(done) == 1:
                emp.next_appraisal_date = done[-1].date_close + relativedelta(months=company.appraisal_plan_second or 6)
            else:
                emp.next_appraisal_date = done[-1].date_close + relativedelta(months=company.appraisal_plan_every or 12)

    def action_open_appraisals(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Appraisal'), 'res_model': 'hr.appraisal',
                'view_mode': 'kanban,list,form', 'domain': [('employee_id', '=', self.id)],
                'context': {'default_employee_id': self.id}}

    def action_open_goals(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Sasaran'), 'res_model': 'hr.appraisal.goal',
                'view_mode': 'list,form', 'domain': [('employee_id', '=', self.id)],
                'context': {'default_employee_id': self.id}}


class AppraisalSettings(models.TransientModel):
    """Pengaturan Appraisal per perusahaan. Dikelola lewat model sendiri agar petugas appraisal
    tidak perlu hak administrator sistem."""
    _name = 'hr.appraisal.settings'
    _description = 'Pengaturan Appraisal'

    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)
    plan_first = fields.Integer('Bulan setelah mulai (penilaian pertama)')
    plan_second = fields.Integer('Bulan kemudian (penilaian kedua)')
    plan_every = fields.Integer('Selanjutnya setiap (bulan)')
    auto = fields.Boolean('Otomatisasi Appraisal')
    feedback_360 = fields.Boolean('Umpan Balik 360')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        c = self.env.company.sudo()
        res.update(company_id=c.id, plan_first=c.appraisal_plan_first, plan_second=c.appraisal_plan_second,
                   plan_every=c.appraisal_plan_every, auto=c.appraisal_auto, feedback_360=c.appraisal_360)
        return res

    def action_save(self):
        self.ensure_one()
        self.company_id.sudo().write({
            'appraisal_plan_first': max(self.plan_first, 1), 'appraisal_plan_second': max(self.plan_second, 1),
            'appraisal_plan_every': max(self.plan_every, 1), 'appraisal_auto': self.auto,
            'appraisal_360': self.feedback_360,
        })
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': self.env._('Pengaturan tersimpan.'), 'type': 'success', 'next': {'type': 'ir.actions.act_window_close'}}}
