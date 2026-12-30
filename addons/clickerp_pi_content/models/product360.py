"""Product 360°: tab Digital (website, URL, status, versi, SEO) dan konten pada tab Pemasaran. Hanya membaca."""
import json

from odoo import models

from odoo.addons.clickerp_pi_dossier.models.product360 import cell

CONTENT_BADGE = {'idea': 'secondary', 'planned': 'secondary', 'drafting': 'info', 'review': 'info', 'approved': 'info', 'scheduled': 'info',
                 'published': 'success', 'update_needed': 'warning', 'unpublished': 'secondary', 'archived': 'secondary'}
PUB_BADGE = {'scheduled': 'info', 'published': 'success', 'stale': 'warning', 'broken': 'danger', 'unpublish_requested': 'warning',
             'unpublished': 'secondary'}
LINK_BADGE = {'ok': 'success', 'broken': 'danger', 'unchecked': 'secondary', 'none': 'warning'}


class Product360(models.AbstractModel):
    _inherit = 'pi.product.360'

    def _label(self, record, field):
        return dict(record._fields[field]._description_selection(self.env)).get(record[field], '')

    def _content_sections(self, template):
        Content = self.env['pi.content']
        contents = Content.search([('product_ids', 'in', template.id), ('state', '!=', 'archived')], limit=30) if Content.has_access('read') else Content
        return [self._tbl(
            self.env._('Konten edukasi & artikel'), [self.env._('Konten'), self.env._('Jenis'), self.env._('Status'), self.env._('Rencana terbit')],
            [[cell(c.title, None, 'pi.content', c.id), self._label(c, 'type'), cell(self._label(c, 'state'), CONTENT_BADGE.get(c.state)),
              self._day(c.planned_date, template)] for c in contents],
            self.env._('Belum ada konten untuk produk ini. Buat dari Produk Intelijen ▸ Konten ▸ Ide Konten.'),
            [self._window(self.env._('Konten Produk'), template.action_pi_open_contents())])]

    def _tab_digital(self, template):
        Website = self.env['pi.website']
        mappings = self.env['pi.product.website'].search([('product_tmpl_id', '=', template.id)])
        pubs = self.env['pi.publication'].search([('content_id.product_ids', 'in', template.id)], order='published_at desc, id desc', limit=60)
        websites = mappings.website_id | pubs.filtered(lambda p: p.state != 'unpublished').website_id
        rows = []
        for website in websites.sorted('name'):
            mapping = mappings.filtered(lambda m, w=website: m.website_id == w)
            live = pubs.filtered(lambda p, w=website: p.website_id == w and p.state in ('published', 'stale', 'broken', 'unpublish_requested'))
            urls = [u for u in [mapping.url] + live.mapped('url') if u]
            rows.append([
                cell(website.name, None, 'pi.website', website.id),
                cell(mapping.url or self.env._('Belum dicatat'), None if mapping.url else 'warning', 'pi.product.website', mapping.id),
                cell(self._label(mapping, 'link_state'), LINK_BADGE.get(mapping.link_state)) if mapping else '',
                '%s' % len(live), '; '.join(dict.fromkeys(urls))])
        sections = [self._tbl(
            self.env._('Website & URL produk'), [self.env._('Website'), self.env._('Halaman produk'), self.env._('Tautan'),
                                                 self.env._('Publikasi tayang'), self.env._('Semua URL')],
            rows, self.env._('Produk ini belum dicatat di website mana pun. Klik "Halaman Website" untuk menambahkan URL.'),
            [self._window(self.env._('Halaman Website'), template.action_pi_open_websites())])]
        pub_rows = []
        for p in pubs:
            seo = json.loads(p.seo_snapshot_json or '{}')
            pub_rows.append([
                cell(p.content_id.title, None, 'pi.publication', p.id), p.website_id.name, p.url or '',
                cell(self._label(p, 'state'), PUB_BADGE.get(p.state)), 'V%s' % p.content_version_id.version_no,
                self._day(p.last_updated_at or p.planned_date, template), seo.get('title') or '',
                '%s' % p.http_status if p.http_status else ''])
        sections.append(self._tbl(
            self.env._('Publikasi konten'), [self.env._('Konten'), self.env._('Website'), self.env._('URL'), self.env._('Status'), self.env._('Versi'),
                                             self.env._('Diperbarui/rencana'), self.env._('Judul SEO'), 'HTTP'],
            pub_rows, self.env._('Belum ada publikasi konten untuk produk ini.')))
        missing = mappings.filtered(lambda m: m.intent == 'publish' and not m.url and not pubs.filtered(
            lambda p, w=m.website_id: p.website_id == w and p.state in ('published', 'stale', 'broken')))
        if missing:
            sections.append({'title': self.env._('Belum tampil di website target'), 'type': 'note', 'level': 'warning',
                             'text': ', '.join(missing.website_id.mapped('name'))})
        sections.append({'title': self.env._('Performa (trafik & pencarian)'), 'type': 'note', 'level': 'info',
                         'text': self.env._('Belum tersedia: data analitik website belum terhubung. Tidak ada angka yang dikarang.')})
        return sections

    def _suggestions(self, template, result, dossier, now):
        out = super()._suggestions(template, result, dossier, now)
        if not self.env['pi.content'].has_access('read'):
            return out
        stale = self.env['pi.content'].search_count([('product_ids', 'in', template.id), ('state', '=', 'update_needed')])
        if stale:
            out.append({'level': 'warning', 'text': self.env._('%s konten perlu diperbarui (tab Pemasaran).', stale)})
        broken = self.env['pi.product.website'].search_count([('product_tmpl_id', '=', template.id), ('link_state', '=', 'broken')]) \
            + self.env['pi.publication'].search_count([('content_id.product_ids', 'in', template.id), ('state', '=', 'broken')])
        if broken:
            out.append({'level': 'danger', 'text': self.env._('%s tautan rusak (tab Digital).', broken)})
        return out
