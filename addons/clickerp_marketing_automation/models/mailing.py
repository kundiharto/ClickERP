from odoo import fields, models


class MailingMailing(models.Model):
    _inherit = 'mailing.mailing'

    marketing_activity_id = fields.Many2one('marketing.activity', 'Aktivitas Otomasi', ondelete='cascade', index='btree_not_null')


    def write(self, vals):
        res = super().write(vals)
        if {'body_html', 'subject', 'body_plaintext'} & set(vals) and not self.env.context.get('ma_sync'):
            for m in self.filtered('marketing_activity_id'):
                act = m.marketing_activity_id
                new = {}
                if 'subject' in vals:
                    new['subject'] = m.subject
                if 'body_html' in vals and act.activity_type == 'send_email':
                    new['body_html'] = m.body_html
                if 'body_plaintext' in vals and act.activity_type == 'send_sms':
                    new['sms_body'] = m.body_plaintext
                if new:
                    act.with_context(ma_sync=True).write(new)
        return res


class MailingTrace(models.Model):
    _inherit = 'mailing.trace'

    marketing_trace_id = fields.Many2one('marketing.trace', 'Jejak Otomasi', ondelete='set null', index='btree_not_null')
