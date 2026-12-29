"""Produk: pencacah halaman website & konten; penanda produk pada artikel pengetahuan (sumber ide konten)."""
from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    pi_website_count = fields.Integer('Halaman Website', compute='_compute_pi_content_counts')
    pi_content_count = fields.Integer('Konten', compute='_compute_pi_content_counts')

    def unlink(self):
        """Baris website-nya dihapus lewat sini, bukan oleh database, supaya alamatnya sempat masuk Riwayat Alamat."""
        self.env['pi.product.website'].sudo().search([('product_tmpl_id', 'in', self.ids)]).unlink()
        return super().unlink()

    def _compute_pi_content_counts(self):
        Mapping = self.env['pi.product.website']
        Content = self.env['pi.content']
        for rec in self:
            rec.pi_website_count = Mapping.search_count([('product_tmpl_id', '=', rec.id)]) if rec.id and Mapping.has_access('read') else 0
            rec.pi_content_count = Content.search_count([('product_ids', 'in', rec.id), ('state', '!=', 'archived')]) \
                if rec.id and Content.has_access('read') else 0

    def action_pi_open_websites(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Halaman Website: %s', self.name), 'res_model': 'pi.product.website',
                'view_mode': 'list,form', 'domain': [('product_tmpl_id', '=', self.id)], 'context': {'default_product_tmpl_id': self.id}}

    def action_pi_open_contents(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Konten: %s', self.name), 'res_model': 'pi.content',
                'view_mode': 'list,kanban,form', 'domain': [('product_ids', 'in', self.id)],
                'context': {'default_product_ids': [(6, 0, self.ids)]}}


class KnowledgeArticle(models.Model):
    _inherit = 'clickerp.knowledge.article'

    pi_product_ids = fields.Many2many('product.template', 'pi_article_product_rel', 'article_id', 'product_tmpl_id', string='Produk Terkait',
                                      help='Artikel ini muncul sebagai sumber ide konten untuk produk yang dipilih.')
