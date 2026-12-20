"""Perluasan daftar putih aksi AI untuk modul-modul baru (tetap selalu butuh persetujuan; tidak mencakup menyetujui/menolak)."""
from odoo.addons.clickerp_ai.models.ai_tools import METHOD_WHITELIST

EXTRA = {
    'sale.order': {'action_invoice_now', 'action_sub_pause', 'action_sub_resume', 'action_sub_renew'},
    'mrp.production': {'action_confirm'},
    'partner.duplicate.candidate': {'action_mark_not_duplicate'},
    'clickerp.partner.address': {'action_mark_verified'},
    'clickerp.anomaly': {'action_confirm', 'action_false_positive'},
}
for _model, _methods in EXTRA.items():
    METHOD_WHITELIST.setdefault(_model, set()).update(_methods)
