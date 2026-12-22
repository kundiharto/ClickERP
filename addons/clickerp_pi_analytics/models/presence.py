"""Bidang Kehadiran Digital: cakupan halaman produk dan kesehatan tautan. Trafik tidak dikarang selama sumbernya belum terhubung."""
from odoo import models

from odoo.addons.clickerp_pi_dossier.models.product360 import cell

from .analytics import pct
from .commercial import ACTIVE_PRODUCT

MAPPING = 'pi.product.website'
PUBLICATION = 'pi.publication'
LIVE = ('published', 'stale', 'unpublish_requested')


class Analytics(models.AbstractModel):
    _inherit = 'pi.analytics'

    def _online_pairs(self):
        """{(produk, website)} yang punya halaman hidup: URL tercatat dan tidak rusak, atau publikasi yang masih tayang."""
        pairs = {(m.product_tmpl_id.id, m.website_id.id) for m in self.env[MAPPING].search([('url', '!=', False), ('broken', '=', False), ('intent', '=', 'publish')])}
        for pub in self.env[PUBLICATION].search([('state', 'in', LIVE)]):
            pairs |= {(p, pub.website_id.id) for p in pub.content_id.product_ids.ids}
        return pairs

    def _m_prs_coverage(self, ctx):
        planned = self.env[MAPPING].search([('intent', '=', 'publish')])
        online = self._online_pairs()
        missing = planned.filtered(lambda m: (m.product_tmpl_id.id, m.website_id.id) not in online)
        return {'value': pct(len(planned) - len(missing), len(planned)), 'action': self._open_ids(self.env._('Belum Tampil'), missing),
                'note': self.env._('%(a)s dari %(b)s rencana tampil.', a=len(planned) - len(missing), b=len(planned)) if planned else ''}

    def _m_prs_products_online(self, ctx):
        products = self.env['product.template'].search(ACTIVE_PRODUCT)
        online = {p for p, _w in self._online_pairs()}
        absent = products.filtered(lambda p: p.id not in online)
        return {'value': pct(len(products) - len(absent), len(products)), 'action': self._open_ids(self.env._('Produk Tanpa Halaman'), absent),
                'note': self.env._('%(a)s dari %(b)s produk aktif.', a=len(products) - len(absent), b=len(products)) if products else ''}

    def _m_prs_broken_pages(self, ctx):
        return self._count_now(self.env._('Halaman Produk Rusak'), MAPPING, [('link_state', '=', 'broken')])

    def _m_prs_broken_publications(self, ctx):
        return self._count_now(self.env._('Publikasi Bertautan Rusak'), PUBLICATION, [('state', '=', 'broken')])

    def _m_prs_stale(self, ctx):
        return self._count_now(self.env._('Halaman Usang'), PUBLICATION, [('state', '=', 'stale')])

    def _m_prs_unpublish(self, ctx):
        return self._count_now(self.env._('Menunggu Ditarik'), PUBLICATION, [('state', '=', 'unpublish_requested')])

    # ------------------------------------------------------------------ rincian
    def _tables_presence(self, ctx):
        _ = self.env._
        online = self._online_pairs()
        rows = []
        for site in self.env['pi.website'].search([]):
            planned = self.env[MAPPING].search([('website_id', '=', site.id), ('intent', '=', 'publish')])
            shown = len(planned.filtered(lambda m: (m.product_tmpl_id.id, m.website_id.id) in online))
            bad = self.env[MAPPING].search_count([('website_id', '=', site.id), ('link_state', '=', 'broken')]) \
                + self.env[PUBLICATION].search_count([('website_id', '=', site.id), ('state', '=', 'broken')])
            rows.append([cell(site.name, None, 'pi.website', site.id), '%s' % len(planned), '%s' % shown,
                         self._format(pct(shown, len(planned)), 'percent') if planned else _('Belum ada rencana'),
                         cell('%s' % bad, 'danger') if bad else '0'])
        return [self._grid(_('Cakupan per website'), [_('Website'), _('Rencana tampil'), _('Sudah tampil'), _('Cakupan'), _('Tautan rusak')], rows, _('Belum ada website terdaftar.'))]

    def _charts_presence(self, ctx):
        return []

    def _rec_presence(self, ctx):
        _ = self.env._
        out = []
        waiting = self.env[PUBLICATION].search([('state', '=', 'unpublish_requested')])
        if waiting:
            out.append(self._rec('danger', _('Tarik %s halaman dari website', len(waiting)), _('Sumbernya sudah tidak berlaku, tetapi halamannya masih bisa dibaca pelanggan.'),
                                 _('Publikasi berstatus Diminta Ditarik'), self._open_ids(_('Menunggu Ditarik'), waiting)))
        broken = self.env[MAPPING].search([('link_state', '=', 'broken')])
        if broken:
            out.append(self._rec('warning', _('Perbaiki %s halaman produk yang tidak dapat dibuka', len(broken)), _('Pelanggan yang membuka tautannya mendapat halaman galat.'),
                                 _('Pemeriksa tautan'), self._open_ids(_('Halaman Produk Rusak'), broken)))
        if self._can_area('demand') and self.env['pi.website'].search_count([]):
            online = {p for p, _w in self._online_pairs()}
            for product, count in self._requested_products(ctx)[:30]:
                if count >= self._min_requests() and product.pi_state == 'active' and product.id not in online:
                    out.append(self._rec('info', _('Tampilkan %s di website', product.name), _('Diminta %(n)s kali dalam %(d)s hari, tetapi tidak ada di website mana pun.', n=count, d=ctx.days),
                                         _('Baris inquiry pelanggan dan Peta Kehadiran'), self._open_ids(product.name, product)))
        return out[:6]
