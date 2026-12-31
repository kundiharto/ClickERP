from odoo import models


class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    def _notify_thread(self, message, **kwargs):
        """Menerapkan profil mengisi puluhan data sekaligus. Catatannya tetap tertulis, tetapi tidak ada yang dikirimi pemberitahuan."""
        return [] if self.env.context.get('clickerp_setup_quiet') else super()._notify_thread(message, **kwargs)


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _notify_security_setting_update(self, subject, content, mail_values=None, **kwargs):
        """Peringatan keamanan tetap sampai kepada orang yang sudah memakai akunnya. Akun yang baru disiapkan belum punya pemakai yang perlu diperingatkan."""
        users = self.filtered('login_date') if self.env.context.get('clickerp_setup_quiet') else self
        return super(ResUsers, users)._notify_security_setting_update(subject, content, mail_values=mail_values, **kwargs)
