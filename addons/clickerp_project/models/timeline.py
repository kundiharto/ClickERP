from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .task import CLOSED

LIMIT = 500


class ProjectTask(models.Model):
    _inherit = 'project.task'

    planned_start = fields.Date('Mulai', copy=False, tracking=True, help='Rencana mulai dikerjakan. Dipakai di linimasa proyek.')

    def _deadline_day(self):
        self.ensure_one()
        return fields.Datetime.context_timestamp(self, self.date_deadline).date() if self.date_deadline else False

    @api.constrains('planned_start', 'date_deadline')
    def _check_planned_start(self):
        for task in self:
            if task.planned_start and task.date_deadline and task.planned_start > task._deadline_day():
                raise ValidationError(self.env._('Tanggal mulai “%s” melewati tenggatnya.', task.name))


class Project(models.Model):
    _inherit = 'project.project'

    def action_timeline(self):
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'clickerp_project_timeline', 'name': self.env._('Linimasa %s', self.name), 'params': {'project_id': self.id}, 'context': {'active_id': self.id}}


class TaskTimeline(models.AbstractModel):
    _name = 'clickerp.task.timeline'
    _description = 'Linimasa Tugas'

    @api.model
    def get_data(self, project_id):
        """Tugas dan milestone satu proyek dengan hak pengguna. Tanggalnya tanggal setempat."""
        project = self.env['project.project'].browse(int(project_id)).exists()
        project.check_access('read')
        Task = self.env['project.task']
        domain = [('project_id', '=', project.id), ('state', '!=', '1_canceled'), ('is_template', '=', False)]
        tasks = Task.search(domain, order='planned_start, date_deadline, sequence, id', limit=LIMIT)
        today, rows = fields.Date.context_today(self), []
        editable = tasks._filtered_access('write')
        for task in tasks:
            end = task._deadline_day()
            start = task.planned_start
            closed = task.state in CLOSED
            waits = [blocker for blocker in task.sudo().depend_on_ids if blocker.state not in CLOSED]
            clash = [b.name for b in waits if start and b.date_deadline and b._deadline_day() >= start]
            rows.append({
                'id': task.id, 'name': task.name, 'start': fields.Date.to_string(start) if start else False, 'end': fields.Date.to_string(end) if end else False,
                'closed': closed, 'late': bool(end and end < today and not closed), 'waiting': [b.name for b in waits], 'clash': clash, 'blockers': task.sudo().depend_on_ids.ids,
                'people': ', '.join(task.sudo().user_ids.mapped('name')), 'stage': task.stage_id.name or '', 'parent': task.parent_id.id or False, 'movable': task in editable and not closed})
        milestones = self.env['project.milestone'].search([('project_id', '=', project.id), ('deadline', '!=', False)]) if self.env['project.milestone'].has_access('read') else []
        return {'project': project.name, 'today': fields.Date.to_string(today), 'tasks': rows, 'truncated': Task.search_count(domain) > LIMIT if len(rows) == LIMIT else False,
                'milestones': [{'id': m.id, 'name': m.name, 'date': fields.Date.to_string(m.deadline), 'reached': m.is_reached} for m in milestones]}

    @api.model
    def move(self, task_id, start=None, end=None):
        """Ubah jadwal satu tugas. Nilai kosong berarti sisi itu tidak diubah; jam tenggat yang lama dipertahankan. Tugas penerusnya tidak digeser diam-diam."""
        task = self.env['project.task'].browse(int(task_id)).exists()
        task.check_access('write')
        vals = {}
        if start:
            vals['planned_start'] = fields.Date.to_date(start)
        if end:
            day = fields.Date.to_date(end)
            old = task._deadline_day()
            vals['date_deadline'] = fields.Datetime.add(task.date_deadline, days=(day - old).days) if old else self.env['clickerp.task.service'].end_of_day(day)
        if vals:
            task.write(vals)
        return True
