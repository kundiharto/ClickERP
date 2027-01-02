"""Selama data lama dimuat, pencatat dan pengirim otomatis diam. Penandanya objek Python, jadi tidak bisa dikirim lewat RPC."""
from odoo import models

LOADING = object()
QUIET = {'migration_loading': LOADING, 'tracking_disable': True, 'mail_create_nolog': True, 'mail_create_nosubscribe': True, 'mail_notrack': True,
         'mail_auto_subscribe_no_notify': True, 'skip_dedupe_check': True, 'no_reset_password': True}


def loading(env):
    return env.context.get('migration_loading') is LOADING


class OwnershipMixin(models.AbstractModel):
    _inherit = 'clickerp.ownership.mixin'

    def _ownership_note(self, before, reason=False):
        """Riwayat aslinya dimuat terpisah beserta tanggalnya. Tanpa ini, semua pelanggan tampak baru berganti PJ hari ini."""
        return None if loading(self.env) else super()._ownership_note(before, reason)


class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    def _notify_thread(self, message, **kwargs):
        return [] if loading(self.env) else super()._notify_thread(message, **kwargs)


class MailMail(models.Model):
    _inherit = 'mail.mail'

    def send(self, auto_commit=False, raise_exception=False, post_send_callback=None):
        """Sampai hari pindah, pelanggan dan vendor tidak menerima email dari sini: sistem lamanya masih melayani mereka."""
        held = self.env['clickerp.migration']._held_mails(self)
        if held:
            held.write({'state': 'cancel', 'failure_reason': self.env._('Tidak dikirim, karena migrasi dari sistem lama belum disahkan.')})
        return super(MailMail, self - held).send(auto_commit=auto_commit, raise_exception=raise_exception, post_send_callback=post_send_callback)
