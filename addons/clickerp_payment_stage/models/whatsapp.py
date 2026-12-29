"""Pesan WhatsApp “barang siap” di pesanan yang menunggu pelunasan, lewat jendela kirim yang sudah ada."""
from odoo import api, models

from odoo.addons.clickerp_wa_hub.models.adapter import money


class WaAdapter(models.AbstractModel):
    _inherit = 'clickerp.wa.adapter'

    @api.model
    def _read(self, record):
        data = super()._read(record)
        if record._name == 'sale.order' and record.state == 'sale':
            gate = record.sudo().pay_stage_ids._before_shipping().filtered(lambda s: s.reached_at and s.state != 'paid')
            data['facts']['goods'] = 'ready' if gate else 'other'
            if gate:
                data['variables'].update(sisa=money(record.env, record._stage_due_amount(), record.currency_id), tahap=gate[0].name)
        return data

    @api.model
    def _on_sent(self, record):
        super()._on_sent(record)
        if record._name == 'sale.order' and record.state == 'sale' and record.sudo().pay_stage_tell:
            record._stage_told()
