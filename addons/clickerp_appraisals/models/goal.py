from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

PROGRESS = [('0', '0%'), ('25', '25%'), ('50', '50%'), ('75', '75%'), ('100', '100%')]


class GoalTag(models.Model):
    _name = 'hr.appraisal.goal.tag'
    _description = 'Tag Sasaran'

    name = fields.Char('Tag', required=True)
    color = fields.Integer('Warna')


class Goal(models.Model):
    _name = 'hr.appraisal.goal'
    _description = 'Sasaran Karyawan'
    _inherit = ['mail.thread']
    _order = 'deadline, id'

    name = fields.Char('Nama Sasaran', required=True, tracking=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, tracking=True)
    company_id = fields.Many2one('res.company', related='employee_id.company_id', store=True)
    manager_id = fields.Many2one('hr.employee', 'Manajer', tracking=True,
                                 compute='_compute_manager', store=True, readonly=False)
    deadline = fields.Date('Tenggat Waktu', tracking=True)
    progress = fields.Selection(PROGRESS, 'Progress', default='0', tracking=True)
    progress_value = fields.Float('Persentase', compute='_compute_progress_value', store=True, recursive=True)
    done = fields.Boolean('Selesai', compute='_compute_progress_value', store=True, recursive=True)
    new_progress_note = fields.Char('Kemajuan baru', help='Catatan singkat yang dicatat di chatter saat progres diubah.')
    tag_ids = fields.Many2many('hr.appraisal.goal.tag', string='Tag')
    description = fields.Html('Deskripsi')
    parent_id = fields.Many2one('hr.appraisal.goal', 'Sasaran Induk', ondelete='cascade', index=True)
    child_ids = fields.One2many('hr.appraisal.goal', 'parent_id', 'Sub-sasaran')

    @api.depends('employee_id')
    def _compute_manager(self):
        for g in self:
            if not g.manager_id:
                g.manager_id = g.employee_id.parent_id

    @api.depends('progress', 'child_ids.progress_value')
    def _compute_progress_value(self):
        for g in self:
            if g.child_ids:
                g.progress_value = sum(g.child_ids.mapped('progress_value')) / len(g.child_ids)
            else:
                g.progress_value = float(g.progress or 0)
            g.done = g.progress_value >= 100

    @api.constrains('parent_id')
    def _check_parent(self):
        if self._has_cycle('parent_id'):
            raise ValidationError(self.env._('Sasaran tidak boleh menjadi induk dirinya sendiri.'))

    def write(self, vals):
        if 'progress' in vals:
            for g in self:
                if g.child_ids:
                    raise UserError(self.env._('Progres sasaran induk dihitung dari sub-sasarannya dan tidak bisa diubah manual.'))
        res = super().write(vals)
        if 'new_progress_note' in vals and vals['new_progress_note']:
            for g in self:
                g.message_post(body=self.env._('Kemajuan: %s', vals['new_progress_note']))
            self.new_progress_note = False
        return res

    def action_save_as_template(self):
        """Salin sasaran (tanpa karyawan) ke perpustakaan templat."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        months = 1
        if self.deadline:
            delta = relativedelta(self.deadline, today)
            months = max(delta.years * 12 + delta.months, 1)
        tmpl = self.env['hr.appraisal.goal.template'].create({
            'name': self.name, 'typical_months': months, 'tag_ids': [(6, 0, self.tag_ids.ids)],
            'description': self.description,
        })
        for child in self.child_ids:
            self.env['hr.appraisal.goal.template'].create({
                'name': child.name, 'parent_id': tmpl.id, 'typical_months': months, 'description': child.description})
        return tmpl.id

    def action_mark_done(self):
        for g in self:
            if g.child_ids:
                g.child_ids.action_mark_done()
            else:
                g.progress = '100'
        return True


class GoalTemplate(models.Model):
    _name = 'hr.appraisal.goal.template'
    _description = 'Templat Sasaran (Perpustakaan)'
    _order = 'name'

    name = fields.Char('Nama', required=True)
    parent_id = fields.Many2one('hr.appraisal.goal.template', 'Templat Sasaran Induk', ondelete='cascade')
    child_ids = fields.One2many('hr.appraisal.goal.template', 'parent_id', 'Sub-sasaran')
    skill_ids = fields.Many2many('hr.skill', string='Keterampilan yang Diharapkan')
    typical_months = fields.Integer('Waktu Biasa (bulan)', required=True, default=3)
    tag_ids = fields.Many2many('hr.appraisal.goal.tag', string='Tag')
    description = fields.Html('Deskripsi')

    def _assign_to(self, employees):
        """Buat sasaran (dan sub-sasaran) dari templat untuk setiap karyawan."""
        Goal = self.env['hr.appraisal.goal']
        today = fields.Date.context_today(self)
        created = Goal
        for tmpl in self.filtered(lambda t: not t.parent_id):
            for emp in employees:
                created |= tmpl._make_goal(emp, today, False)
        return created

    def _make_goal(self, employee, today, parent):
        self.ensure_one()
        goal = self.env['hr.appraisal.goal'].create({
            'name': self.name, 'employee_id': employee.id, 'manager_id': employee.parent_id.id,
            'deadline': today + relativedelta(months=self.typical_months or 1),
            'tag_ids': [(6, 0, self.tag_ids.ids)], 'description': self.description,
            'parent_id': parent.id if parent else False,
        })
        for child in self.child_ids:
            child._make_goal(employee, today, goal)
        return goal
