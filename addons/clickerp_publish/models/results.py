"""Hasil memberi tahu permintaannya. Tidak ada status yang diketik dua kali."""
from odoo import api, models

from ..lib import registry
from .request import CLOSED, CONTENT, LIVE_PAGE


class Content(models.Model):
    _inherit = 'pi.content'

    def write(self, vals):
        res = super().write(vals)
        if 'state' in vals:
            self._follow_requests()
        if vals.get('owner_id'):
            self.env['pi.creative.request'].sudo().search([('content_ids', 'in', self.ids), ('state', 'not in', CLOSED)])._hand_over()
        return res

    def action_start(self):
        """Konten dari permintaan bisa lahir tanpa penulis. Yang mulai menulis menjadi pemiliknya, supaya pekerjaannya tetap terlihat."""
        user = self.env.user
        if not user._is_superuser() and user.has_group(CONTENT):
            free = self.filtered(lambda c: not c.owner_id)
            free.write({'owner_id': user.id})
            self.env['pi.creative.request'].sudo().search([('content_ids', 'in', free.ids), ('assignee_id', '=', False), ('state', 'not in', CLOSED)]).write({'assignee_id': user.id})
        return super().action_start()

    def _follow_requests(self):
        self.env['pi.creative.request'].sudo().search([('content_ids', 'in', self.ids), ('state', 'not in', CLOSED)])._follow_results()


class Publication(models.Model):
    _inherit = 'pi.publication'

    def write(self, vals):
        res = super().write(vals)
        if 'state' in vals:
            for rec in self.sudo().filtered(lambda p: p.state in LIVE_PAGE):
                self.env['pi.product.website']._page_live(rec.content_id.product_ids, rec.website_id, publication=rec)
            self.sudo().content_id._follow_requests()
        return res


class ProductWebsite(models.Model):
    _inherit = 'pi.product.website'

    @api.model
    def _page_live(self, products, website, publication=None, page=None):
        """Halaman baru tayang: permintaan "Tampilkan di Website" untuk produknya ikut maju."""
        found = self.env['pi.creative.request'].sudo().search([('result_kind', '=', registry.PUBLICATION), ('state', 'not in', CLOSED), ('product_ids', 'in', products.ids),
                                                               ('company_id', '=', website.company_id.id), '|', ('website_ids', '=', False), ('website_ids', 'in', website.ids)])
        for request in found:
            request.write({'publication_ids': [(4, publication.id)]} if publication else {'page_ids': [(4, page.id)]})

    def _note_live(self):
        for rec in self.sudo().filtered(lambda m: m.url and not m.broken and m.intent == 'publish'):
            self._page_live(rec.product_tmpl_id, rec.website_id, page=rec)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.filtered('url')._note_live()
        return records

    def write(self, vals):
        res = super().write(vals)
        if {'url', 'intent', 'broken'} & set(vals):
            self._note_live()
        if 'intent' in vals:        # website yang kini dilarang tidak perlu ditunggu lagi
            self.env['pi.creative.request'].sudo().search([('result_kind', '=', registry.PUBLICATION), ('state', 'not in', CLOSED), ('product_ids', 'in', self.product_tmpl_id.ids)])._follow_results()
        return res
