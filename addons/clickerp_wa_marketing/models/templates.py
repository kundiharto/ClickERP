from odoo import models

from odoo.addons.clickerp_marketing_automation.models.templates import TEMPLATES

from .activity import WA

UNPAID = "[('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial'))]"
TEMPLATES.update({
    'wa_invoice_reminder': {
        'name': 'Pengingat Faktur lewat WhatsApp', 'group': 'WhatsApp', 'model': 'account.move', 'trigger': 'date', 'date_field': 'invoice_date_due', 'date_offset': -3,
        'domain': UNPAID,
        'description': 'Mengingatkan faktur 3 hari sebelum jatuh tempo, pada hari jatuh tempo, dan 7 hari sesudahnya. Berhenti sendiri begitu lunas. '
                       'Pelanggan yang ditangani Tindak Lanjut Piutang tidak ditagih lagi setelah jatuh tempo.',
        'activities': [
            {'key': 'a', 'type': WA, 'name': 'H-3: menjelang jatuh tempo', 'wa_template': 'clickerp_wa_hub.template_invoice_before'},
            {'key': 'b', 'type': 'wait', 'name': 'Sampai hari jatuh tempo', 'interval_number': 3, 'interval_type': 'days'},
            {'key': 'c', 'parent': 'b', 'type': WA, 'name': 'H+0: jatuh tempo hari ini', 'wa_template': 'clickerp_wa_hub.template_invoice_today'},
            {'key': 'd', 'type': 'wait', 'name': 'Sampai 7 hari terlambat', 'interval_number': 10, 'interval_type': 'days'},
            {'key': 'e', 'parent': 'd', 'type': WA, 'name': 'H+7: lewat jatuh tempo', 'wa_template': 'clickerp_wa_hub.template_invoice_overdue'},
        ],
    },
    'wa_quotation_followup': {
        'name': 'Tindak Lanjut Penawaran lewat WhatsApp', 'group': 'WhatsApp', 'model': 'sale.order', 'trigger': 'filter', 'domain': "[('state', '=', 'sent')]",
        'description': 'Dua hari setelah penawaran terkirim, tanyakan lewat WhatsApp. Bila tidak dibalas dalam 3 hari, jadwalkan telepon.',
        'activities': [
            {'key': 'a', 'type': 'wait', 'name': 'Tunggu 2 hari', 'interval_number': 2, 'interval_type': 'days'},
            {'key': 'b', 'parent': 'a', 'type': WA, 'name': 'Tanyakan penawaran', 'wa_template': 'clickerp_wa_marketing.template_quotation_followup'},
            {'key': 'c', 'parent': 'b', 'type': 'wait_condition', 'name': 'Dibalas dalam 3 hari?', 'condition_mode': 'interaction', 'interaction': 'reply', 'source': 'b',
             'timeout_number': 3, 'timeout_type': 'days'},
            {'key': 'd', 'parent': 'c', 'branch': 'no', 'type': 'create_activity', 'name': 'Jadwalkan telepon', 'activity_summary': 'Telepon soal penawaran', 'activity_deadline_days': 1},
        ],
    },
    'wa_promo': {
        'name': 'Promosi lewat WhatsApp', 'group': 'WhatsApp', 'model': 'res.partner', 'trigger': 'manual', 'domain': "[('customer_rank', '>', 0)]",
        'description': 'Kirim promosi ke kontak yang Anda pilih. Isi pesannya diubah dulu, lalu disetujui Pengelola WhatsApp.',
        'activities': [{'key': 'a', 'type': WA, 'name': 'Kirim promosi', 'wa_template': 'clickerp_wa_marketing.template_promo', 'wa_valid_days': 0}],
    },
})


class MarketingTemplates(models.AbstractModel):
    _inherit = 'marketing.campaign.templates'

    def _activity_vals(self, node):
        vals = super()._activity_vals(node)
        if node['type'] == WA:
            vals['wa_template_id'] = self.env.ref(node['wa_template']).id
            if 'wa_valid_days' in node:
                vals['wa_valid_days'] = node['wa_valid_days']
        return vals
