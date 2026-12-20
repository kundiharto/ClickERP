from odoo import models

LAYOUT = 'mail.mail_notification_light'   # footer sudah dimerek ClickERP oleh views/footer_templates.xml


class MailTemplate(models.Model):
    _inherit = 'mail.template'

    def clickerp_send(self, record, email_to, attachment_ids=None, email_from=None, **ctx):
        """Kirim templat ke alamat email tertentu memakai layout bermerek. Nilai dinamis non-rekaman dikirim lewat
        `ctx` dan dibaca templat sebagai `ctx.get('...')`. Mengembalikan id mail.mail (antrean, bukan kirim langsung)."""
        self.ensure_one()
        values = {'email_to': email_to, 'auto_delete': True}
        if attachment_ids:
            values['attachment_ids'] = [(6, 0, list(attachment_ids))]
        if email_from:
            values['email_from'] = email_from
        return self.sudo().with_context(**ctx).send_mail(
            record.id, force_send=False, email_values=values, email_layout_xmlid=LAYOUT)
