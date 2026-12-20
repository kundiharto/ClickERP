from odoo import api, fields, models
from odoo.exceptions import UserError


class SurveyUserInput(models.Model):
    _inherit = 'survey.user_input'

    appraisal_id = fields.Many2one('hr.appraisal', 'Appraisal', index='btree_not_null', ondelete='cascade')

    def action_resend_appraisal_feedback(self):
        for answer in self.filtered(lambda a: a.appraisal_id and a.state != 'done'):
            self.env['hr.appraisal.feedback.wizard']._notify(answer)
        return True
