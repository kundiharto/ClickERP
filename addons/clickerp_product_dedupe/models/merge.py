"""Penggabungan produk yang aman.

Yang tidak pernah disentuh: jurnal, dokumen yang sudah dikonfirmasi, dan gerakan stok yang sudah selesai. Semuanya tetap memakai produk lama.
Yang pindah ke produk yang dipertahankan: draf, harga pemasok, dokumen, dan sisa stok (dengan nilai yang sama). Produk lama diarsipkan, tidak dihapus.
Semuanya terjadi dalam satu transaksi; bila nilai persediaan sebelum dan sesudahnya berbeda, seluruhnya dibatalkan."""
import logging
from collections import defaultdict

import psycopg2
from markupsafe import Markup

from odoo import api, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import SQL, mute_logger

from odoo.addons.clickerp_pi_core.models.product import BLOCKED_STATES
from odoo.addons.clickerp_pi_core.models.util import internal

_logger = logging.getLogger(__name__)

# Draf dipindahkan langsung di database supaya harga, nama, dan pajak yang sudah ditulis di baris itu tidak dihitung ulang.
DRAFT_LINES = [
    ('sale.order.line', [('order_id.state', 'in', ('draft', 'sent'))]),
    ('purchase.order.line', [('order_id.state', 'in', ('draft', 'sent', 'to approve'))]),
    # Faktur draf dari pesanan yang sudah dikonfirmasi mengikuti pesanannya, jadi tetap memakai produk lama.
    ('account.move.line', [('parent_state', '=', 'draft'), ('sale_line_ids', '=', False), ('purchase_line_id', '=', False)]),
]
# (model, bidang produk, syarat). Baris yang tidak bisa pindah karena sudah ada padanannya tetap di produk lama dan dicatat di jejak.
MOVE = [
    ('product.supplierinfo', 'product_tmpl_id', []),
    ('product.pricelist.item', 'product_tmpl_id', []),
    ('mrp.bom', 'product_tmpl_id', []),
    ('mrp.bom.line', 'product_id', []),
    ('mrp.bom.byproduct', 'product_id', []),
    ('stock.warehouse.orderpoint', 'product_id', []),
    ('stock.putaway.rule', 'product_id', []),
    ('stock.storage.category.capacity', 'product_id', []),
    ('sale.order.template.line', 'product_id', []),
    ('customer.product.reference', 'product_id', []),
    ('product.combo.item', 'product_id', []),
    ('loyalty.reward', 'reward_product_id', []),
    ('project.project', 'fsm_labor_product_id', []),
    ('res.company', 'sale_discount_product_id', []),
    ('clickerp.subscription.plan.price', 'product_id', []),
    ('clickerp.mps.line', 'product_id', []),
    ('clickerp.eco', 'product_tmpl_id', [('state', 'in', ('draft', 'progress'))]),
    ('pi.inquiry.line', 'product_tmpl_id', [('inquiry_id.state', 'not in', ('won', 'lost', 'cancelled'))]),
    ('pi.catalog.line', 'product_tmpl_id', [('catalog_id.state', '=', 'draft')]),
    ('pi.offer', 'product_tmpl_id', []),
    ('pi.landed.cost.sheet', 'product_tmpl_id', []),
    ('pi.supplier.quotation.line', 'product_tmpl_id', []),
    ('pi.product.spec', 'product_tmpl_id', []),
    ('pi.product.capability', 'product_tmpl_id', []),
    ('pi.product.application', 'product_tmpl_id', []),
    ('pi.product.faq', 'product_tmpl_id', []),
    ('pi.product.website', 'product_tmpl_id', []),
    ('pi.product.relation', 'from_tmpl_id', []),
    ('pi.product.relation', 'to_tmpl_id', []),
]
# Bidang daftar produk pada dokumen dan aturan: produk lama diganti dengan yang dipertahankan.
MOVE_LISTS = [
    ('clickerp.documents.document', 'pi_product_ids'), ('clickerp.knowledge.article', 'pi_product_ids'), ('pi.content', 'product_ids'),
    ('pi.creative.request', 'product_ids'), ('pi.catalog', 'product_ids'),
    ('product.template', 'optional_product_ids'), ('clickerp.quality.point', 'product_ids'), ('marketing.campaign', 'event_product_ids'),
    ('loyalty.rule', 'product_ids'), ('loyalty.reward', 'discount_product_ids'),
]
OWN_LISTS = ['product_tag_ids', 'optional_product_ids', 'route_ids', 'uom_ids', 'pi_secondary_categ_ids', 'pi_industry_ids']
# Isian kosong pada produk yang dipertahankan dilengkapi dari produk lama.
FILL = ['default_code', 'barcode', 'pi_part_number', 'pi_brand', 'pi_model', 'pi_manufacturer_id', 'description_sale', 'description_purchase',
        'description', 'weight', 'volume', 'image_1920']
# Isi spesifikasi yang dibandingkan. Sejalan berarti tidak ada atribut yang nilainya bertentangan.
SPEC_VALUES = ['value_number', 'value_min', 'value_max', 'value_text', 'value_enum', 'value_bool', 'accuracy', 'resolution', 'operating_condition']
HISTORY = [('sale.order.line', 'product_id'), ('purchase.order.line', 'product_id'), ('account.move.line', 'product_id'), ('stock.move', 'product_id')]


class MergeBase(models.AbstractModel):
    _name = 'clickerp.merge.base'
    _description = 'Alat bersama penggabungan aman'
    _kind = None

    def _is_builtin(self, record):
        return bool(self.env['ir.model.data'].sudo().search_count([
            ('model', '=', record._name), ('res_id', '=', record.id), ('module', 'not in', ('__export__', '__import__'))], limit=1))

    def _move_field(self, model, fname, domain, old, new, moved, kept, extra=None):
        """Pindahkan satu per satu. `extra(baris)` memberi nilai pendamping, atau None bila baris itu tidak boleh pindah.
        Yang ditolak aturan atau sudah ada padanannya dibiarkan di data lama, tidak pernah dihapus."""
        if model not in self.env or fname not in self.env[model]._fields:
            return
        Model = self.env[model].sudo().with_context(active_test=False, tracking_disable=True, mail_notrack=True, pi_no_dedupe=True, pi_skip_revision=True)
        label = self.env['ir.model']._get(model).name
        for record in Model.search([(fname, '=', old.id), *domain]):
            name = record.display_name or label
            companion = extra(record) if extra else {}
            if companion is None:
                kept[label].append(name)
                continue
            values = {fname: new.id, **companion}
            try:
                with mute_logger('odoo.sql_db'), self.env.cr.savepoint():
                    internal(record).write(values)
                moved[label].append(name)
            except (psycopg2.Error, UserError, ValidationError, AccessError):
                kept[label].append(name)

    def _move_list(self, model, fname, old, new, moved, kept):
        if model not in self.env or fname not in self.env[model]._fields or self.env[model]._fields[fname].type != 'many2many':
            return
        Model = self.env[model].sudo().with_context(active_test=False, tracking_disable=True, mail_notrack=True)
        label = self.env['ir.model']._get(model).name
        skip = (old | new).ids if model == old._name else []
        if Model._fields[fname].store:
            records = Model.search([(fname, 'in', old.ids), ('id', 'not in', skip)])
        else:   # daftar yang disimpan di dalam syarat aturan, misalnya kategori pada aturan harga
            records = Model.search([]).filtered(lambda r: old in r[fname])
        for record in records:
            try:
                with mute_logger('odoo.sql_db'), self.env.cr.savepoint():
                    internal(record).write({fname: [(3, old.id), (4, new.id)]})
                moved[label].append(record.display_name)
            except (psycopg2.Error, UserError, ValidationError, AccessError):
                kept[label].append(record.display_name)

    @api.model
    def _effects(self, winner, loser):
        """Akibat di luar data yang dipindahkan, untuk dibaca sebelum menggabungkan dan disimpan di jejaknya."""
        return []

    @api.model
    def _summary(self, groups):
        lines = []
        for label, names in groups.items():
            shown = ', '.join(str(n) for n in names[:10])
            more = self.env._(' dan %s lainnya', len(names) - 10) if len(names) > 10 else ''
            lines.append(f'{label} ({len(names)}): {shown}{more}')
        return '\n'.join(lines) or False

    def _run(self, winner, loser):
        """Jalankan penggabungan. Hak akses diperiksa pemanggilnya (wizard)."""
        winner, loser = winner.sudo(), loser.sudo()
        self.env.cr.execute(SQL('SELECT id FROM %s WHERE id IN %s ORDER BY id FOR UPDATE', SQL.identifier(winner._table), tuple((winner | loser).ids)))
        blockers = self.sudo()._blockers(winner, loser)
        if blockers:
            raise UserError('\n'.join(blockers))
        with self.env.cr.savepoint():
            log = self.sudo()._merge(winner, loser)
        self.env[f'product.{"category." if self._kind == "category" else ""}duplicate.pair']._record_merge(winner, loser)
        return log

    def _post(self, winner, loser, log):
        parts = [self.env._('"%s" digabung ke data ini oleh %s.', loser.name, self.env.user.name)]
        for title, text in ((self.env._('Dipindahkan'), log.moved), (self.env._('Stok'), log.stock), (self.env._('Dilengkapi'), log.filled),
                            (self.env._('Tetap di data lama'), log.kept), (self.env._('Yang ikut berubah'), log.effects)):
            if text:
                parts.append(f'{title}:\n{text}')
        body = Markup('<br/><br/>').join(Markup('<br/>').join(part.split('\n')) for part in parts)
        winner.message_post(body=body, subtype_xmlid='mail.mt_note')
        loser.message_post(body=self.env._('Digabung ke "%s" oleh %s, lalu diarsipkan. Riwayat transaksinya tetap di sini.', winner.name, self.env.user.name),
                           subtype_xmlid='mail.mt_note')


class ProductMerge(models.AbstractModel):
    _name = 'clickerp.product.merge'
    _inherit = 'clickerp.merge.base'
    _description = 'Penggabungan Produk'
    _kind = 'product'

    # ------------------------------------------------------------------ pemeriksaan
    @api.model
    def _variant(self, template):
        return template.sudo().with_context(active_test=False).product_variant_ids[:1]

    def _promo_products(self):
        """Produk yang dibuat sistem untuk baris potongan promo dan kartu hadiah. Bukan barang dagangan, dan tidak boleh diarsipkan."""
        if 'loyalty.reward' not in self.env:
            return self.env['product.template']
        return self.env['loyalty.reward'].sudo().search([]).discount_line_product_id.product_tmpl_id

    def _history(self, template):
        """{model: jumlah baris} transaksi produk, untuk ditampilkan dan memilih yang dipertahankan."""
        variants = template.sudo().with_context(active_test=False).product_variant_ids
        return {model: self.env[model].sudo().with_context(active_test=False).search_count([(fname, 'in', variants.ids)])
                for model, fname in HISTORY if model in self.env}

    @api.model
    def _suggest(self, a, b):
        """Yang disarankan dipertahankan: bawaan sistem, lalu yang boleh dijual, lalu yang paling banyak dipakai, lalu yang paling lama."""
        def rank(product):
            product = product.sudo()
            return (product.active, self._is_builtin(product), product.pi_state not in BLOCKED_STATES, sum(self._history(product).values()), -product.id)
        winner = max((a | b).sudo(), key=rank)
        return winner, (a | b).sudo() - winner

    @api.model
    def _blockers(self, winner, loser):
        """Alasan penggabungan ini belum aman, dalam kalimat yang menyebut apa yang harus dilakukan."""
        env = self.env
        out = []
        if not winner or not loser or winner == loser:
            return [env._('Pilih dua produk yang berbeda.')]
        if winner.merged_into_id or loser.merged_into_id:
            return [env._('Salah satu produk ini sudah pernah digabung.')]
        both = winner | loser
        for product in both:
            if len(product.with_context(active_test=False).product_variant_ids) != 1 or product.attribute_line_ids:
                out.append(env._('"%s" memakai varian. Produk bervarian belum bisa digabung otomatis.', product.name))
        if out:
            return out
        if self._is_builtin(loser):
            out.append(env._('"%s" adalah produk bawaan sistem. Pertahankan produk itu.', loser.name))
        if loser in self._promo_products():
            out.append(env._('"%s" dipakai program promosi yang aktif. Pertahankan produk itu, atau arsipkan programnya dulu.', loser.name))
        for fname in ('type', 'is_storable', 'uom_id', 'tracking', 'lot_valuated', 'service_tracking'):
            field = winner._fields.get(fname)
            if field and winner[fname] != loser[fname]:
                show = (lambda p, f=field, n=fname: p[n].display_name if f.type == 'many2one' else dict(f._description_selection(env)).get(p[n], p[n])
                        if f.type == 'selection' else (env._('ya') if p[n] else env._('tidak')))
                out.append(env._('%(field)s berbeda: "%(a)s" %(va)s, "%(b)s" %(vb)s. Samakan dulu.', field=field._description_string(env),
                                 a=winner.name, va=show(winner), b=loser.name, vb=show(loser)))
        if winner.company_id != loser.company_id and winner.company_id:
            out.append(env._('Produk yang dipertahankan hanya untuk %s, sedangkan yang lain tidak. Samakan perusahaannya dulu.', winner.company_id.name))
        if winner.pi_blocked != loser.pi_blocked:
            out.append(env._('Salah satunya sedang diblokir karena keselamatan atau penarikan. Selesaikan blokirnya dulu.'))
        if winner.pi_state in BLOCKED_STATES and loser.pi_state not in BLOCKED_STATES:
            out.append(env._('"%s" masih kandidat. Pertahankan produk yang sudah aktif.', winner.name))
        return out + self._open_documents(loser) + self._stock_blockers(winner, loser)

    def _open_documents(self, loser):
        """Pesanan yang masih berjalan harus selesai dulu dengan produk lamanya."""
        env, variant = self.env, self._variant(loser)
        names = []
        if 'stock.move' in env:
            for move in env['stock.move'].sudo().search([('product_id', '=', variant.id), ('state', 'not in', ('done', 'cancel'))], limit=30):
                names.append(move.picking_id.name or move.reference or move.origin or env._('pergerakan stok #%s', move.id))
        if 'mrp.production' in env:
            names += env['mrp.production'].sudo().search([('product_id', '=', variant.id), ('state', 'not in', ('done', 'cancel'))], limit=10).mapped('name')
        orders = env['sale.order'].sudo()
        if 'sub_state' in orders._fields:
            names += orders.search([('order_line.product_id', '=', variant.id), ('sub_state', 'in', ('progress', 'paused'))], limit=10).mapped('name')
        names = list(dict.fromkeys(names))
        if not names:
            return []
        more = env._(' dan lainnya') if len(names) > 5 else ''
        return [env._('"%(p)s" masih dipakai dokumen yang berjalan: %(docs)s%(more)s. Selesaikan atau batalkan dulu.',
                      p=loser.name, docs=', '.join(names[:5]), more=more)]

    def _quants(self, variant):
        return self.env['stock.quant'].sudo().search([('product_id', '=', variant.id), ('location_id.usage', 'in', ('internal', 'transit')), ('quantity', '!=', 0)])

    def _stock_blockers(self, winner, loser):
        env = self.env
        if 'stock.quant' not in env:
            return []
        out = []
        quants = self._quants(self._variant(loser))
        if any(q.quantity < 0 for q in quants) or (quants and any(q.quantity < 0 for q in self._quants(self._variant(winner)))):
            out.append(env._('Ada stok minus. Rapikan dulu lewat penyesuaian stok di Inventaris ▸ Operasi ▸ Inventaris Fisik.'))
        if any(not q.company_id for q in quants):
            out.append(env._('"%s" sedang dalam perjalanan antarperusahaan. Selesaikan pengirimannya dulu.', loser.name))
        if quants and 'lot_valuated' in loser._fields and loser.lot_valuated:
            out.append(env._('"%s" dinilai per nomor seri atau lot dan masih punya stok. Habiskan stoknya dulu.', loser.name))
        return out

    # ------------------------------------------------------------------ akibat
    @api.model
    def _spec_conflicts(self, winner, loser):
        """Nama atribut yang nilainya bertentangan. Atribut yang hanya dimiliki satu produk bukan pertentangan."""
        if 'pi.product.spec' not in self.env:
            return []
        mine, theirs = ({spec.attribute_id: tuple(spec[f] or False for f in SPEC_VALUES) for spec in self.env['pi.product.spec'].sudo().search(
            [('product_tmpl_id', '=', product.id), ('filled', '=', True)])} for product in (winner, loser))
        return [attribute.name for attribute, value in theirs.items() if attribute in mine and mine[attribute] != value]

    def _compiled_catalogs(self, loser):
        return self.env['pi.catalog'].sudo().search([('state', '=', 'compiled'), ('line_ids.product_tmpl_id', '=', loser.id)]) if 'pi.catalog' in self.env else []

    def _spec_assets(self, loser):
        """Brosur dan materi lain yang memuat angka teknis produk ini."""
        Document = self.env.get('clickerp.documents.document')
        if Document is None or 'pi_spec_stale' not in Document._fields:
            return []
        return Document.sudo().search([('pi_product_ids', 'in', loser.id), ('pi_asset_type_id.spec_sensitive', '=', True), ('pi_creative_state', '!=', 'retired')])

    @api.model
    def _effects(self, winner, loser):
        env, out = self.env, []
        Page = env.get('pi.product.website')
        if Page is not None and hasattr(Page, '_merge_effects'):
            out += Page._merge_effects(winner, loser)
        if catalogs := self._compiled_catalogs(loser):
            out.append(env._('Katalog ini kembali ke Draf dan harus disusun ulang: %s.', ', '.join(catalogs.mapped('display_name'))))
        if conflicts := self._spec_conflicts(winner, loser):
            out.append(env._('Spesifikasinya berbeda pada %(a)s. Yang berlaku nilai dari "%(p)s".', a=', '.join(conflicts), p=winner.name))
            contents = env['pi.content'].sudo().search([('product_ids', 'in', loser.id), ('state', '!=', 'archived')]) if 'pi.content' in env else []
            if contents:
                out.append(env._('Konten yang harus ditinjau ulang: %s.', ', '.join(f'"{title}"' for title in contents.mapped('title'))))
            if assets := self._spec_assets(loser):
                out.append(env._('Aset yang harus diperiksa sebelum dipakai lagi: %s.', ', '.join(assets.mapped('name'))))
        return out

    # ------------------------------------------------------------------ pelaksanaan
    def _merge(self, winner, loser):
        moved, kept, filled = defaultdict(list), defaultdict(list), []
        effects, same, outdated = self._effects(winner, loser), not self._spec_conflicts(winner, loser), self._spec_assets(loser)
        old, new = self._variant(loser), self._variant(winner)
        gallery = winner._pi_merged_gallery(loser) if hasattr(winner, '_pi_merged_gallery') else None      # sebelum fotonya berpindah
        stock, value_note = self._transfer_stock(winner, loser)
        self._move_drafts(old, new, moved)
        for model, fname, domain in MOVE:
            is_variant = model in self.env and fname in self.env[model]._fields and self.env[model]._fields[fname].comodel_name == 'product.product'
            self._move_field(model, fname, domain, old if is_variant else loser, new if is_variant else winner, moved, kept,
                             extra=self._extra_values(model, old, new, winner))
        for model, fname in MOVE_LISTS:
            is_variant = model in self.env and fname in self.env[model]._fields and self.env[model]._fields[fname].comodel_name == 'product.product'
            self._move_list(model, fname, old if is_variant else loser, new if is_variant else winner, moved, kept)
        self._move_documents(loser, winner, old, new, moved)
        self._move_files(loser, winner, old, new, moved, kept)
        self._reset_catalogs(winner, loser)
        self._fold_pages(loser, winner, moved, kept)
        if outdated and not same:
            internal(outdated).write({'pi_spec_stale': True, 'pi_spec_stale_revision': winner.pi_spec_revision})
        if 'pi.content' in self.env and hasattr(self.env['pi.content'], '_merge_snapshots'):
            self.env['pi.content']._merge_snapshots(winner, loser, same)
        for fname in OWN_LISTS:
            if fname not in winner._fields:
                continue
            extra = loser[fname] - winner[fname]
            if extra._name == winner._name:
                extra -= winner | loser
            if extra:
                winner.write({fname: [(4, record.id) for record in extra]})
        # Nilai diambil sebelum barcode lama dikosongkan; barcode tidak boleh dipakai dua produk.
        take = {f: loser[f] for f in FILL if f in winner._fields and loser[f] and not winner[f]}
        costs = {c: loser.with_company(c).standard_price for c in self.env['res.company'].sudo().search([])
                 if not winner.with_company(c).standard_price and loser.with_company(c).standard_price}
        old_barcode = loser.barcode
        values = {'active': False, 'merged_into_id': winner.id}
        if take.get('barcode'):
            values['barcode'] = False
        internal(loser).with_context(pi_no_dedupe=True).write(values)
        if take:
            internal(winner).with_context(pi_no_dedupe=True, pi_skip_revision=True).write({f: v.id if isinstance(v, models.BaseModel) else v for f, v in take.items()})
            filled = [winner._fields[f]._description_string(self.env) for f in take]
        if gallery:
            winner._pi_take_gallery(loser, gallery, 'image_1920' in take)
        for company, cost in costs.items():
            winner.with_company(company).standard_price = cost
            filled.append(self.env._('Harga pokok (%s)', company.name))
        self.env.flush_all()
        note = []
        if old_barcode and not take.get('barcode'):
            note.append(self.env._('Barcode lama: %s', old_barcode))
        if loser.default_code and winner.default_code != loser.default_code:
            note.append(self.env._('Kode lama: %s', loser.default_code))
        history = [f'{self.env["ir.model"]._get(m).name}: {n}' for m, n in self._history(loser).items() if n]
        log = self.env['clickerp.merge.log'].create({
            'kind': 'product', 'winner_name': winner.name, 'winner_ref': winner.id, 'loser_name': loser.name, 'loser_ref': loser.id,
            'user_id': self.env.user.id, 'moved': self._summary(moved), 'stock': '\n'.join(stock) or False, 'stock_value': '\n'.join(value_note) or False,
            'kept': '\n'.join(filter(None, [self._summary(kept), *note, *history])) or False, 'filled': ', '.join(filled) or False,
            'effects': '\n'.join(effects) or False})
        if hasattr(winner, '_pi_dossier_refresh'):
            winner._pi_dossier_refresh()
        self._post(winner, loser, log)
        winner._pi_refresh_eligibility()
        return log

    def _extra_values(self, model, old, new, winner):
        """Nilai pendamping saat memindahkan satu baris, supaya aturan milik produk yang dipertahankan tetap menang."""
        if model in ('product.supplierinfo', 'mrp.bom'):
            field = 'seller_ids' if model == 'product.supplierinfo' else 'bom_ids'
            last = max(winner[field].mapped('sequence') or [0])
            return lambda record: {'sequence': last + 1 + max(record.sequence, 0), **({'product_id': new.id} if record.product_id else {})}
        if model == 'product.pricelist.item':
            taken = {(r.pricelist_id.id, r.min_quantity) for r in self.env[model].sudo().search([('product_tmpl_id', '=', winner.id)])}

            def values(record):
                if (record.pricelist_id.id, record.min_quantity) in taken:
                    return None   # sudah ada harganya: aturan lama tidak boleh menimpa
                return {'product_id': new.id} if record.product_id else {}
            return values
        if model == 'pi.product.capability':   # hanya satu parameter utama per produk
            has_primary = any(winner.pi_capability_ids.mapped('is_primary'))
            return lambda record: {**({'product_id': new.id} if record.product_id else {}), **({'is_primary': False} if has_primary else {})}
        return None

    def _move_drafts(self, old, new, moved):
        self.env.flush_all()
        for model, domain in DRAFT_LINES:
            if model not in self.env:
                continue
            Model = self.env[model].sudo().with_context(active_test=False)
            domain = [leaf for leaf in domain if leaf[0].split('.')[0] in Model._fields]
            lines = Model.search([('product_id', '=', old.id), *domain])
            if not lines:
                continue
            self.env.cr.execute(SQL('UPDATE %s SET product_id = %s WHERE id IN %s', SQL.identifier(Model._table), new.id, tuple(lines.ids)))
            parent = 'move_id' if model == 'account.move.line' else 'order_id'
            for document in lines[parent]:
                moved[self.env['ir.model']._get(document._name).name].append(document.display_name)
        self.env.invalidate_all()

    def _move_documents(self, loser, winner, old, new, moved):
        if 'product.document' not in self.env:
            return
        for source, target in ((loser, winner), (old, new)):
            documents = self.env['product.document'].sudo().with_context(active_test=False).search([('res_model', '=', source._name), ('res_id', '=', source.id)])
            if documents:
                documents.write({'res_id': target.id})
                moved[self.env._('Dokumen produk')] += documents.mapped('name')

    def _move_files(self, loser, winner, old, new, moved, kept):
        """Datasheet, manual, dan sertifikat di Dokumen tertaut lewat model dan nomor, bukan lewat bidang produk."""
        for source, target in ((loser, winner), (old, new)):
            self._move_field('clickerp.documents.document', 'res_id', [('res_model', '=', source._name)], source, target, moved, kept)

    def _reset_catalogs(self, winner, loser):
        """Katalog yang sudah disusun tetapi belum dirilis masih memuat produk lama di isinya, jadi harus disusun ulang."""
        for catalog in self._compiled_catalogs(loser):
            internal(catalog).write({'state': 'draft'})
            catalog.message_post(body=self.env._('"%(a)s" digabung ke "%(b)s". Klik "Susun" lagi sebelum dirilis.', a=loser.name, b=winner.name))

    def _fold_pages(self, loser, winner, moved, kept):
        """Halaman website yang bentrok disatukan. Alamat yang tidak dipakai lagi masuk Riwayat Alamat, bukan hilang."""
        Page = self.env.get('pi.product.website')
        if Page is None or not hasattr(Page, '_fold_into'):
            return
        Page, label = Page.sudo(), self.env['ir.model']._get(Page._name).name
        for page in Page.search([('product_tmpl_id', '=', loser.id)]):
            keeper = Page.search([('product_tmpl_id', '=', winner.id), ('website_id', '=', page.website_id.id)], limit=1)
            if not keeper:
                continue
            name, lost = page.display_name, page._fold_into(keeper)
            if name in kept[label]:
                kept[label].remove(name)
            moved[label].append(f'{name} → {keeper.display_name}')
            if lost:
                kept[self.env._('Alamat lama di Riwayat Alamat')].append(lost)
        if not kept[label]:
            del kept[label]
        Page.search([('product_tmpl_id', '=', winner.id)])._apply_exclusion()

    # ------------------------------------------------------------------ stok
    def _stock_value(self, products, company):
        products = products.with_company(company).with_context(allowed_company_ids=company.ids)
        products.invalidate_recordset()
        return sum(products.mapped('total_value')) if 'total_value' in products._fields else 0.0

    def _transfer_stock(self, winner, loser):
        """Keluar dari produk lama dan masuk ke produk yang dipertahankan, di lokasi, lot, dan nilai yang sama.
        Mengembalikan (catatan jumlah, catatan nilai); yang kedua hanya untuk yang berhak melihat biaya."""
        if 'stock.quant' not in self.env:
            return [], []
        old, new = self._variant(loser), self._variant(winner)
        lines, money = [], []
        for company, quants in self._quants(old).grouped('company_id').items():
            env = self.with_company(company).with_context(allowed_company_ids=company.ids, inventory_name=self.env._('Digabung: %(a)s → %(b)s', a=loser.name, b=winner.name)).env
            quants, source, target = quants.with_env(env), old.with_env(env), new.with_env(env)
            valued = 'product.value' in env
            before = self._stock_value(source | target, company)
            on_hand, cost = target.qty_available, target.standard_price
            incoming = quantity = 0.0
            for quant in quants:
                loss = source.property_stock_inventory or env['stock.location'].search([('usage', '=', 'inventory'), ('company_id', 'in', (company.id, False))], limit=1)
                location, amount, package, lot = quant.location_id, quant.quantity, quant.package_id, quant.lot_id
                values = quant._get_inventory_move_values(amount, location, loss, package_id=package)
                out = self._finish(env['stock.move'].create(values))
                back = quant._get_inventory_move_values(amount, loss, location, package_dest_id=package)
                back['product_id'] = target.id
                back['move_line_ids'][0][2].update(product_id=target.id, lot_id=self._lot_for(lot, target).id)
                move = env['stock.move'].create(back)
                if valued and out.is_out:
                    # Nilai ditetapkan sebelum selesai supaya biaya rata-rata dan jurnalnya langsung benar.
                    env['product.value'].create({'move_id': move.id, 'value': -out.value, 'company_id': company.id}).description = \
                        self.env._('Nilai dibawa dari "%s" saat digabung', loser.name)
                    incoming += -out.value
                    quantity += amount
                self._finish(move)
                lines.append(self.env._('%(qty)g %(uom)s di %(loc)s%(lot)s', qty=amount, uom=source.uom_id.name, loc=location.display_name,
                                        lot=f' ({lot.name})' if lot else ''))
            if valued and quantity and target.cost_method == 'standard' and not target.uom_id.is_zero(on_hand + quantity):
                # Metode standar menilai stok dari harga pokok, jadi harga pokoknya dirata-rata agar nilai totalnya tetap.
                average = (on_hand * cost + incoming) / (on_hand + quantity)
                if abs(average - cost) > 1e-6:
                    target.standard_price = average
                    money.append(self.env._('Harga pokok "%(p)s" menjadi %(cost)s agar nilai persediaan tetap', p=winner.name,
                                            cost=company.currency_id.format(average)))
            env.flush_all()
            after = self._stock_value(source | target, company)
            if abs(after - before) > max(company.currency_id.rounding, abs(before) * 1e-6):
                _logger.warning('Penggabungan produk %s ke %s dibatalkan: nilai persediaan %s menjadi %s', loser.id, winner.id, before, after)
                raise UserError(self.env._('Penggabungan dibatalkan karena nilai persediaan akan berubah. Tidak ada data yang diubah.'))
            if valued and before:
                money.append(self.env._('Nilai persediaan %(c)s tetap %(v)s', c=company.name, v=company.currency_id.format(after)))
        return lines, money

    def _finish(self, move):
        move.with_context(ignore_dest_packages=True)._action_done()
        if move.state != 'done':
            raise UserError(self.env._('Penggabungan dibatalkan: stok tidak dapat dipindahkan. Tidak ada data yang diubah.'))
        return move

    def _lot_for(self, lot, target):
        """Nomor lot yang sama pada produk yang dipertahankan."""
        if not lot:
            return lot
        Lot = lot.sudo()
        found = Lot.search([('product_id', '=', target.id), ('name', '=', lot.name), ('company_id', 'in', (lot.company_id.id, False))], limit=1)
        return found or Lot.create({**lot.copy_data()[0], 'product_id': target.id, 'name': lot.name})
