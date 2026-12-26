from odoo import models


class MailMessage(models.Model):
    _inherit = 'mail.message'

    # “Aktivitas Terbaru” mengambil beberapa peristiwa terakhir dari ratusan ribu pesan. Dengan indeks ini tabelnya tidak perlu dibaca seluruhnya.
    _clickerp_recent_events = models.Index('(date DESC, id DESC, subtype_id, model)')
