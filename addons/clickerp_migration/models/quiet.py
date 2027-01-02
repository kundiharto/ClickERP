"""Selama data lama dimuat, pencatat dan pengirim otomatis diam. Penandanya objek Python, jadi tidak bisa dikirim lewat RPC."""
from odoo import models

LOADING = object()
QUIET = {'migration_loading': LOADING, 'tracking_disable': True, 'mail_create_nolog': True, 'mail_create_nosubscribe': True, 'mail_notrack': True,
         'mail_auto_subscribe_no_notify': True, 'skip_dedupe_check': True, 'no_reset_password': True}


def loading(env):
    return env.context.get('migration_loading') is LOADING


HUSHED = 'clickerp_migration_hushed'      # di kursor: hitungan susulan berjalan tanpa konteks pemuatnya


class TrackMixin(models.AbstractModel):
    _inherit = 'mail.track.mixin'

    def _track_disabled(self):
        return self.env.cr.cache.get(HUSHED) or super()._track_disabled()


class OwnershipMixin(models.AbstractModel):
    _inherit = 'clickerp.ownership.mixin'

    def _ownership_note(self, before, reason=False):
        """Riwayat aslinya dimuat terpisah beserta tanggalnya. Tanpa ini, semua pelanggan tampak baru berganti PJ hari ini."""
        return None if loading(self.env) else super()._ownership_note(before, reason)


class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    def _notify_thread(self, message, **kwargs):
        return [] if loading(self.env) else super()._notify_thread(message, **kwargs)


    def message_post(self, **kwargs):
        """“Baris ditambahkan” dan sejenisnya bukan kejadian hari ini."""
        return self.env['mail.message'] if loading(self.env) else super().message_post(**kwargs)


class ActivityMixin(models.AbstractModel):
    _inherit = 'mail.activity.mixin'

    def activity_schedule(self, *args, **kwargs):
        """Pesanan bertahun lalu tidak menjadi tugas hari ini."""
        if loading(self.env) or self.env.cr.cache.get(HUSHED):
            return self.env['mail.activity']
        return super().activity_schedule(*args, **kwargs)


class DomainEvent(models.Model):
    _inherit = 'clickerp.domain.event'

    def _emit(self, code, record=None, payload=None, key=None):
        """Riwayat bukan peristiwa: penghitung waktu, pemicu, dan pengingat tidak bekerja untuk dokumen lama."""
        return self.browse() if loading(self.env) else super()._emit(code, record=record, payload=payload, key=key)


class InsightProcess(models.AbstractModel):
    _inherit = 'clickerp.insight.process'

    def _note_move(self, record, before, after, at, user_id=False, exact=True):
        return None if loading(self.env) else super()._note_move(record, before, after, at, user_id=user_id, exact=exact)


class MailMail(models.Model):
    _inherit = 'mail.mail'

    def send(self, auto_commit=False, raise_exception=False, post_send_callback=None):
        """Sampai hari pindah, pelanggan dan vendor tidak menerima email dari sini: sistem lamanya masih melayani mereka."""
        held = self.env['clickerp.migration']._held_mails(self)
        if held:
            held.write({'state': 'cancel', 'failure_reason': self.env._('Tidak dikirim, karena migrasi dari sistem lama belum disahkan.')})
        return super(MailMail, self - held).send(auto_commit=auto_commit, raise_exception=raise_exception, post_send_callback=post_send_callback)
