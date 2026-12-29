"""Produk × Website: satu baris per pasangan, dengan keadaan yang masing-masing dibaca dari pemiliknya.

Rencananya milik baris ini. Konten, persetujuan, dan publikasi milik modul Konten; tidak ada yang disalin atau bisa diketik di sini."""
from odoo import api, fields, models

from odoo.addons.clickerp_pi_content.models.content import STATES
from odoo.addons.clickerp_pi_content.models.presence import CELLS, PUB_CELL
from odoo.addons.clickerp_pi_content.models.publication import PUB_STATES
from odoo.addons.clickerp_pi_content.models.version import VERSION_STATES

RANK = {code: order for order, (code, _label, _badge) in enumerate(CELLS)}
LIVE = ('published', 'stale', 'broken', 'unpublish_requested')


class ProductWebsite(models.Model):
    _inherit = 'pi.product.website'

    content_state = fields.Selection([('none', 'Belum ada'), *STATES], 'Konten', compute='_compute_matrix', search='_search_content_state')
    approval_state = fields.Selection([('none', 'Belum diajukan'), *VERSION_STATES], 'Persetujuan', compute='_compute_matrix', search='_search_approval_state')
    publication_state = fields.Selection([('none', 'Belum tayang'), ('page', 'Halaman tercatat'), ('forbidden', 'Masih tayang, padahal dilarang'), *PUB_STATES], 'Publikasi', compute='_compute_matrix', search='_search_publication_state')
    delivery_state = fields.Selection([('manual', 'Dicatat manual')], 'Pengiriman', compute='_compute_matrix', help='Pengiriman otomatis ke website belum tersambung. Halamannya ditayangkan orang, lalu dicatat.')
    index_state = fields.Selection([('unwatched', 'Belum dipantau')], 'Indeks', compute='_compute_matrix', help='Keberadaannya di mesin pencari belum dipantau.')
    matrix_content_id = fields.Many2one('pi.content', 'Kontennya', compute='_compute_matrix')
    matrix_publication_id = fields.Many2one('pi.publication', 'Publikasinya', compute='_compute_matrix')
    live_version = fields.Char('Versi Tayang', compute='_compute_matrix')
    live_since = fields.Datetime('Tayang Sejak', compute='_compute_matrix')
    trouble = fields.Char('Galat Terakhir', compute='_compute_matrix')
    product_ready = fields.Boolean('Produk Siap', compute='_compute_product_ready')

    @api.depends('product_tmpl_id', 'website_id', 'intent', 'url', 'broken', 'last_error')
    @api.depends_context('uid')
    def _compute_matrix(self):
        contents, publications = self._matrix_sources()
        for rec in self:
            key = (rec.product_tmpl_id.id, rec.website_id.id)
            shown = publications.get(key, self.env['pi.publication'])
            content = shown.content_id or contents.get(key, self.env['pi.content'])
            version = content.current_version_id
            live = shown if shown.state in LIVE else shown.browse()
            rec.matrix_content_id, rec.matrix_publication_id = content, shown
            rec.content_state = content.state or 'none'
            rec.approval_state = version.state or 'none'
            rec.publication_state = 'forbidden' if rec._still_up(shown) else shown.state or ('broken' if rec.broken else 'page' if rec.url else 'none')
            rec.delivery_state, rec.index_state = 'manual', 'unwatched'
            rec.live_version = f'V{live.content_version_id.version_no}' if live else False
            rec.live_since = live.published_at
            rec.trouble = (shown.block_reason or shown.last_error or rec.last_error or '').split('\n')[0] or False

    def _still_up(self, publication):
        """Dilarang tampil, tetapi halamannya masih ada. Yang sudah diminta ditarik punya keadaannya sendiri; alamat yang dicatat manual hanya bisa dikosongkan orang."""
        self.ensure_one()
        return self.intent == 'do_not_publish' and (publication.state in ('published', 'stale') or not publication and bool(self.url) and not self.broken)

    def _matrix_sources(self):
        """({pasangan: konten terbaru}, {pasangan: publikasi yang paling perlu perhatian}), sekali cari untuk semua baris."""
        products, sites, contents, publications = self.product_tmpl_id, self.website_id, {}, {}
        if not products or not sites:
            return contents, publications
        for content in self.env['pi.content'].search([('product_ids', 'in', products.ids), ('website_ids', 'in', sites.ids), ('state', '!=', 'archived')], order='id desc'):
            for product in content.product_ids.ids:
                for site in content.website_ids.ids:
                    contents.setdefault((product, site), content)
        for pub in self.env['pi.publication'].search([('content_id.product_ids', 'in', products.ids), ('website_id', 'in', sites.ids), ('state', '!=', 'unpublished')], order='id desc'):
            for product in pub.content_id.product_ids.ids:
                key = (product, pub.website_id.id)
                if key not in publications or RANK[PUB_CELL[pub.state]] < RANK[PUB_CELL[publications[key].state]]:
                    publications[key] = pub
        return contents, publications

    def _compute_product_ready(self):
        ready = {(row.product_tmpl_id.id, row.company_id.id) for row in self.env['clickerp.product.readiness'].sudo().search([('product_tmpl_id', 'in', self.product_tmpl_id.ids), ('ready', '=', True)])}
        for rec in self:
            rec.product_ready = (rec.product_tmpl_id.id, rec.company_id.id) in ready

    def _search_matrix(self, name, operator, value):
        if operator != 'in':
            return NotImplemented
        return [('id', 'in', [rec.id for rec in self.search([]) if rec[name] in value])]

    def _search_content_state(self, operator, value):
        return self._search_matrix('content_state', operator, value)

    def _search_approval_state(self, operator, value):
        return self._search_matrix('approval_state', operator, value)

    def _search_publication_state(self, operator, value):
        return self._search_matrix('publication_state', operator, value)

    def action_open_matrix_content(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'pi.content', 'res_id': self.matrix_content_id.id, 'views': [(False, 'form')]}
