from odoo import models


class ResSession(models.Model):
    _inherit = 'res.session'

    def _compute_session_info(self):
        """Saat formulir pengguna diubah, sesinya berupa salinan sementara. Kode inti mencarinya dengan ID pengguna sementara itu dan gagal
        (KeyError), sehingga izin tidak dapat diberikan ke pengguna yang sedang login. Salinan mengambil isinya dari sesi aslinya."""
        drafts = self.filtered(lambda s: not isinstance(s.id, int))
        super(ResSession, self - drafts)._compute_session_info()
        for session in drafts:
            origin = session._origin
            for name in ('device_ids', 'ip_address', 'user_agent', 'country', 'city', 'first_activity'):
                session[name] = origin[name]
