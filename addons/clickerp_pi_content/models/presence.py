"""Peta Kehadiran Digital (UI/UX §12): matriks produk × website. Agregasi baca-saja dengan hak akses pengguna."""
from odoo import api, models
from odoo.exceptions import AccessError

BASE = 'clickerp_pi_core.group_pi_user'
# urutan = prioritas: keadaan yang paling perlu perhatian menang
CELLS = [('broken', 'Tautan rusak', 'danger'), ('unpublish', 'Diminta ditarik', 'warning'), ('stale', 'Usang', 'warning'),
         ('published', 'Terbit', 'success'), ('url', 'URL tercatat', 'success'), ('scheduled', 'Terjadwal', 'info'),
         ('missing', 'Belum tampil', 'warning'), ('excluded', 'Tidak ditampilkan', 'secondary')]
PUB_CELL = {'broken': 'broken', 'unpublish_requested': 'unpublish', 'stale': 'stale', 'published': 'published', 'scheduled': 'scheduled'}


class PresenceMap(models.AbstractModel):
    _name = 'pi.presence.map'
    _description = 'Peta Kehadiran Digital (agregasi baca-saja)'

    def _check_user(self):
        if not (self.env.su or self.env.user.has_group(BASE)):
            raise AccessError(self.env._('Peta Kehadiran untuk pengguna Product Intelligence.'))

    def _collect(self, product_domain=None):
        """{(produk, website): {jenis_sel: tanggal/kosong}} dari pemetaan dan publikasi yang boleh dibaca."""
        extra = [('product_tmpl_id', 'in', product_domain)] if product_domain is not None else []
        data = {}

        def add(key, kind, date=''):
            data.setdefault(key, {})[kind] = date
        for m in self.env['pi.product.website'].search(extra):
            key = (m.product_tmpl_id.id, m.website_id.id)
            data.setdefault(key, {})
            if m.intent == 'do_not_publish':
                add(key, 'excluded')
            elif m.broken:
                add(key, 'broken')
            elif m.url:
                add(key, 'url')
            else:
                add(key, 'missing')
        pub_domain = [('state', '!=', 'unpublished')]
        if product_domain is not None:
            pub_domain.append(('content_id.product_ids', 'in', product_domain))
        for p in self.env['pi.publication'].search(pub_domain):
            for product in p.content_id.product_ids:
                if product_domain is not None and product.id not in product_domain:
                    continue
                date = p.published_at or p.planned_date
                add((product.id, p.website_id.id), PUB_CELL[p.state], self.env['pi.product.360']._day(date, product))
        return data

    @api.model
    def _cell(self, kinds):
        for code, label, badge in CELLS:
            if code in kinds:
                return {'status': code, 'label': self.env._(label), 'badge': badge, 'date': kinds[code]}
        return {'status': 'none', 'label': '', 'badge': '', 'date': ''}

    @api.model
    def get_matrix(self, search='', only='all', offset=0, limit=40):
        self._check_user()
        websites = self.env['pi.website'].search([], order='name')
        product_ids = None
        if (search or '').strip():
            found = self.env['product.template'].search(['|', ('name', 'ilike', search.strip()), ('default_code', 'ilike', search.strip())], limit=200)
            product_ids = found.ids
        data = self._collect(product_ids)
        grid = {}
        for (product_id, website_id), kinds in data.items():
            grid.setdefault(product_id, {})[website_id] = self._cell(kinds)
        for product_id in product_ids or []:
            grid.setdefault(product_id, {})     # pencarian juga menampilkan produk yang belum ada di mana pun
        counts = {code: sum(1 for cells in grid.values() for c in cells.values() if c['status'] == code) for code in ('broken', 'stale', 'missing')}
        wanted = {'broken': ('broken',), 'stale': ('stale', 'unpublish'), 'missing': ('missing',)}.get(only)
        ids = [pid for pid, cells in grid.items() if not wanted or any(c['status'] in wanted for c in cells.values())]
        products = self.env['product.template'].search([('id', 'in', ids)], order='name, id')
        page = products[offset:offset + limit]
        return {
            'websites': [{'id': w.id, 'name': w.name, 'host': w.host} for w in websites],
            'rows': [{'id': p.id, 'name': p.name, 'code': p.default_code or '',
                      'cells': {str(w): c for w, c in grid.get(p.id, {}).items()}} for p in page],
            'total': len(products), 'counts': counts, 'offset': offset, 'limit': limit}

    @api.model
    def get_cell(self, product_id, website_id):
        self._check_user()
        product = self.env['product.template'].browse(int(product_id)).exists()
        website = self.env['pi.website'].browse(int(website_id)).exists()
        if not product or not website:
            raise AccessError(self.env._('Produk atau website tidak ditemukan.'))
        mapping = self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id), ('website_id', '=', website.id)], limit=1)
        pubs = self.env['pi.publication'].search([('content_id.product_ids', 'in', product.id), ('website_id', '=', website.id)],
                                                 order='id desc', limit=20)
        labels = dict(pubs._fields['state']._description_selection(self.env))
        return {
            'product': product.name, 'website': website.name,
            'mapping': {'id': mapping.id, 'url': mapping.url or '', 'http_status': mapping.http_status or '',
                        'checked': self.env['pi.product.360']._fmt_dt(mapping.last_checked_at, product), 'error': mapping.last_error or ''} if mapping else None,
            'publications': [{'id': p.id, 'title': p.content_id.title, 'url': p.url or '', 'state': labels.get(p.state, ''),
                              'version': p.content_version_id.version_no, 'date': self.env['pi.product.360']._day(p.published_at or p.planned_date, product),
                              'http_status': p.http_status or '', 'reason': p.block_reason or p.last_error or ''} for p in pubs]}
