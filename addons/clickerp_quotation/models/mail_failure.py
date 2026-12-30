"""Email penawaran yang gagal keluar. Status penawaran berubah saat dikirim, bukan saat diterima, jadi kegagalannya disebutkan di formulir."""
from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    quote_mail_message_id = fields.Many2one('mail.message', 'Email Penawaran Terakhir', readonly=True, copy=False, ondelete='set null', index='btree_not_null')
    quote_mail_failure = fields.Text('Email Penawaran Gagal', compute='_compute_quote_mail_failure', compute_sudo=True)

    def message_post(self, **kwargs):
        message = super().message_post(**kwargs)
        # Kiriman dari tombol Kirim, bukan obrolan atau pro forma.
        if message and self.env.context.get('mark_so_as_sent') and not self.env.context.get('proforma'):
            self.sudo().quote_mail_message_id = message
        return message

    @api.depends('state', 'quote_mail_message_id')
    def _compute_quote_mail_failure(self):
        for order in self:
            message = order.quote_mail_message_id
            ours = order.state in ('draft', 'sent') and message.model == 'sale.order' and message.res_id == order._origin.id
            # Hanya penerima yang dituju; salinan ke pengikut internal yang gagal tidak berarti pelanggan tidak menerimanya.
            failed = message.notification_ids.filtered(
                lambda n: n.notification_type == 'email' and n.notification_status in ('bounce', 'exception')
                and (not n.res_partner_id or n.res_partner_id in message.partner_ids)) if ours else message.notification_ids.browse()
            order.quote_mail_failure = '\n'.join(dict.fromkeys(order._quote_mail_reason(n) for n in failed)) or False

    def _quote_mail_reason(self, notification):
        """Siapa yang tidak menerima, sebabnya, dan apa yang perlu dibenahi."""
        _ = self.env._
        partner, detail = notification.res_partner_id, (notification.failure_reason or '').strip()
        who = notification.mail_email_address or partner.name
        address = _('Alamat email di kontaknya kosong atau tidak sah saat dikirim.')
        check = _('Periksa alamatnya di kontak pelanggan, lalu klik Kirim Ulang.')
        admin = _('Administrator memeriksanya di Pengaturan ▸ Teknis ▸ Email ▸ Server - Surat Keluar, lalu klik Kirim Ulang.')
        known = {
            'mail_email_missing': (address, check),
            'mail_email_invalid': (address, check),   # inti juga memakai ini untuk alamat yang kosong
            'mail_bounce': (_('Ditolak oleh server email penerima.'), check),
            'mail_smtp': (_('Server email tidak bisa dihubungi.'), admin),
            'mail_spam': (_('Ditahan server email karena dianggap spam.'), admin),
            'mail_from_missing': (_('Alamat email pengirim belum diatur.'), admin),
            'mail_from_invalid': (_('Alamat email pengirim tidak sah.'), admin),
        }
        cause, action = known.get(notification.failure_type) or (_('Pesan server: %s', detail[:200]) if detail else _('Sebabnya tidak diketahui.'), admin)
        return ' '.join((_('%s tidak menerimanya.', who), cause, action))
