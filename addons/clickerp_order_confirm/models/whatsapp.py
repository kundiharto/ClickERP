"""Sambungan ke WhatsApp: petugas boleh mengirim untuk pesanan sales lain selama konfirmasinya berjalan, dan balasan pelanggan membangunkannya."""
from odoo import api, models


class WaAccess(models.AbstractModel):
    _inherit = 'clickerp.wa.access'

    @api.model
    def _confirming(self, user, record):
        if record._name != 'sale.order' or not record.sudo().exists():
            return False
        order = record.sudo()
        return order._order_confirm_current().state in ('requested', 'sent') and self.env['clickerp.sale.control']._confirm_is_handler(user, order.company_id)

    @api.model
    def _in_charge(self, user, record):
        return super()._in_charge(user, record) or self._confirming(user, record)

    @api.model
    def _departments(self, user, record):
        wanted = super()._departments(user, record)
        return ['finance', *wanted] if self._confirming(user, record) else wanted


class WaAdapter(models.AbstractModel):
    _inherit = 'clickerp.wa.adapter'

    @api.model
    def _read(self, record):
        data = super()._read(record)
        if record._name == 'sale.order' and data['facts'].get('intent') == 'order_confirm':
            data['variables'].update(record._order_confirm_variables())
        return data


class WaDispatchLog(models.Model):
    _inherit = 'clickerp.wa.dispatch.log'

    def _note_reply(self, moment, summary=''):
        result = super()._note_reply(moment, summary)
        if self.res_model == 'sale.order':
            self.env['clickerp.order.confirmation'].sudo().search([('wa_log_id', 'in', self.ids), ('state', '=', 'sent')])._note_reply(self.sudo().reply_summary or '')
        return result
