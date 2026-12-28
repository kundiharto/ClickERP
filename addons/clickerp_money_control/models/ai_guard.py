"""Asisten AI boleh membaca kasusnya untuk meringkas, tetapi tidak mengubah status, menetapkan pemilik, atau melihat rekening dan baris asli dari bank.
Pengajuan, kontak, dan berkas pelanggan (`clickerp.refund.`) tertutup seluruhnya lewat BLOCKED_MODELS di `clickerp_ai`."""
from odoo.addons.clickerp_ai.models.ai_tools import SECRET_FIELDS, WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({'clickerp.fund.case', 'clickerp.money.event', 'clickerp.money.chain', 'clickerp.fund.owner', 'clickerp.fund.note', 'clickerp.fund.answer', 'clickerp.money.setup'})
SECRET_FIELDS.update({'sender_account', 'transaction_details'})
