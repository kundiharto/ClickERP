from odoo import fields, models


class HrJob(models.Model):
    _inherit = 'hr.job'

    hcm_criterion_ids = fields.One2many('hcm.recruit.criterion', 'job_id', 'Kriteria Wawancara', copy=True)
    hcm_questions = fields.Text('Pertanyaan Wawancara')

    def action_hcm_draft_description(self):
        self.ensure_one()
        return self.env['hcm.ai.draft']._start('job', self)

    def action_hcm_draft_questions(self):
        self.ensure_one()
        return self.env['hcm.ai.draft']._start('questions', self)
