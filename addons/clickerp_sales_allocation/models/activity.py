from odoo import fields, models


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    missed_on = fields.Date('Pertama Terlewat', readonly=True, copy=False, help='Tenggat yang sudah lewat saat tanggalnya digeser.')

    def write(self, vals):
        """Menggeser sebelum tenggat itu wajar. Menggeser sesudah lewat tidak menghapus keterlambatannya."""
        if vals.get('date_deadline'):
            today = fields.Date.context_today(self)
            for activity in self.filtered(lambda a: not a.missed_on and a.date_deadline and a.date_deadline < today and str(vals['date_deadline']) != str(a.date_deadline)):
                super(MailActivity, activity).write({'missed_on': activity.date_deadline})
        return super().write(vals)
