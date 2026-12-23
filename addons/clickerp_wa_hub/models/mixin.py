from odoo import api, fields, models


class WaMixin(models.AbstractModel):
    """Tombol “Kirim WA” dan lencana “WA (N)” untuk sebuah dokumen. Tidak menambah kolom maupun field wajib."""
    _name = 'clickerp.wa.mixin'
    _description = 'Dokumen dengan WhatsApp'

    wa_message_count = fields.Integer('Pesan WhatsApp', compute='_compute_wa_message_count')
    wa_enabled = fields.Boolean('WhatsApp Tersedia', compute='_compute_wa_enabled')

    def _compute_wa_message_count(self):
        groups = self.env['clickerp.wa.dispatch.log'].sudo()._read_group([('res_model', '=', self._name), ('res_id', 'in', self.ids)], ['res_id'], ['__count'])
        counts = dict(groups)
        for rec in self:
            rec.wa_message_count = counts.get(rec.id, 0)

    @api.depends_context('uid')
    def _compute_wa_enabled(self):
        binding = self.env['clickerp.wa.model.binding']._for_model(self._name)
        self.wa_enabled = bool(binding) and binding.dispatch_mode != 'disabled'

    def action_wa_compose(self):
        self.ensure_one()
        return self.env['clickerp.wa.composer'].action_open(self._name, self.id)

    def action_wa_history(self):
        self.ensure_one()
        return self.env['clickerp.wa.history'].action_open(self._name, self.id)


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'clickerp.wa.mixin']


class AccountMove(models.Model):
    _name = 'account.move'
    _inherit = ['account.move', 'clickerp.wa.mixin']
