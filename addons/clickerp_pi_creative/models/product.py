"""Produk: pencacah aset/permintaan/katalog dan tombol ke Studio Kreatif."""
from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    pi_asset_count = fields.Integer('Aset Kreatif', compute='_compute_pi_creative_counts')
    pi_creative_request_count = fields.Integer('Permintaan Kreatif', compute='_compute_pi_creative_counts')

    def _compute_pi_creative_counts(self):
        Doc = self.env['clickerp.documents.document']
        Req = self.env['pi.creative.request']
        for rec in self:
            rec.pi_asset_count = Doc.search_count([('pi_product_ids', 'in', rec.id), ('pi_creative_state', '!=', 'retired')]) if rec.id else 0
            rec.pi_creative_request_count = Req.search_count([('product_ids', 'in', rec.id), ('state', 'not in', ('delivered', 'cancelled'))]) if rec.id else 0

    def action_pi_open_assets(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aset Kreatif: %s', self.name), 'res_model': 'clickerp.documents.document',
                'view_mode': 'kanban,list,form', 'domain': [('pi_product_ids', 'in', self.id)],
                'context': {'default_pi_product_ids': [(6, 0, self.ids)], 'default_folder_id': self.env.ref('clickerp_pi_creative.folder_pi_creative').id,
                            'search_default_group_state': 0}}

    def action_pi_open_creative_requests(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Permintaan Kreatif: %s', self.name), 'res_model': 'pi.creative.request',
                'view_mode': 'kanban,list,form', 'domain': [('product_ids', 'in', self.id)], 'context': {'default_product_ids': [(6, 0, self.ids)]}}

    def action_pi_new_creative_request(self):
        """Jalur cepat: permintaan kreatif baru dari produk. Brief langsung terisi dari dossier produk (audiens, pesan, klaim terverifikasi)."""
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Permintaan Kreatif Baru'), 'res_model': 'pi.creative.request', 'view_mode': 'form',
                'views': [(False, 'form')], 'context': {'default_product_ids': [(6, 0, self.ids)], 'default_title': self.env._('Materi %s', self.name)}}
