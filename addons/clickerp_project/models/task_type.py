from odoo import api, fields, models


class ProjectTaskType(models.Model):
    _inherit = 'project.task.type'

    task_limit = fields.Integer('Batas Tugas', help='Jumlah tugas yang wajar di tahap ini. Bila terlewati, kepala kolomnya berubah warna; tugas tetap bisa dipindahkan. Nol berarti tanpa batas.')

    _task_limit = models.Constraint('CHECK(task_limit >= 0)', 'Batas tugas tidak boleh negatif.')

    @api.model
    def task_limits(self, stage_ids):
        """{id tahap: batas} untuk kepala kolom papan tugas; tahap tanpa batas tidak ikut."""
        if not self.env.user.has_group('clickerp_project.group_project_planning'):
            return {}
        return {stage.id: stage.task_limit for stage in self.search([('id', 'in', stage_ids), ('task_limit', '>', 0)])}
