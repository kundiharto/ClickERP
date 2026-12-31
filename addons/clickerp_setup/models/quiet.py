from odoo import models


class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    def _notify_thread(self, message, **kwargs):
        """Menerapkan profil mengisi puluhan data sekaligus. Catatannya tetap tertulis, tetapi tidak ada yang dikirimi pemberitahuan."""
        return [] if self.env.context.get('clickerp_setup_quiet') else super()._notify_thread(message, **kwargs)
