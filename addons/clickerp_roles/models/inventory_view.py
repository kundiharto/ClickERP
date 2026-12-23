from odoo import api, models


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    @api.model
    def action_view_inventory(self):
        """Saringan "Perhitungan Saya" hanya dipasang bila memang ada hitungan yang ditugaskan;
        tanpa itu staf gudang melihat daftar kosong dan mengira stoknya hilang."""
        action = super().action_view_inventory()
        context = action.get('context') or {}
        if context.get('search_default_my_count') and not self.search_count([('user_id', '=', self.env.uid)], limit=1):
            action['context'] = {key: value for key, value in context.items() if key != 'search_default_my_count'}
        return action
