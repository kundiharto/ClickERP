"""Master Merek (DK-29). Satu merek satu nama; ejaan lain menjadi "Nama Lain".

Teks `product.template.pi_brand` tetap ada untuk modul yang memakainya, tetapi isinya selalu mengikuti master (satu arah).
Siapa pun yang mengisi produk boleh menulis merek baru: merek itu langsung bisa dipakai sebagai usulan, dan Admin Produk yang memutuskan."""
from collections import Counter, defaultdict

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import SQL

from odoo.addons.clickerp_pi_core.models.product import PRODUCT_ADMIN
from odoo.addons.clickerp_pi_core.models.util import brand_key, internal, is_internal

from ..lib.terms import similarity, split_terms

STATES = [('candidate', 'Diusulkan'), ('active', 'Aktif'), ('discontinued', 'Tidak Diproduksi Lagi'), ('merged', 'Digabung'), ('rejected', 'Ditolak')]
CLOSED = ('merged', 'rejected')
PROTECTED = {'state', 'merged_into_id', 'proposed_by', 'decided_by', 'decided_at'}
SIMILAR = 0.5       # ditampilkan di "Merek Mirip"
TOO_SIMILAR = 0.6   # pembuatan cepat berhenti dulu dan membuka form lengkap


class Brand(models.Model):
    _name = 'pi.brand'
    _description = 'Merek'
    _inherit = ['mail.thread']
    _order = 'name'
    _rec_names_search = ['name', 'synonyms']

    name = fields.Char('Nama Merek', required=True, tracking=True)
    synonyms = fields.Text('Nama Lain', help='Ejaan, singkatan, atau nama lama merek ini, satu per baris. Dipakai saat mencari, mengimpor, dan '
                                             'mencocokkan permintaan pelanggan.')
    name_key = fields.Char(compute='_compute_keys', store=True)
    search_key = fields.Char(compute='_compute_keys', store=True, index='trigram')
    country_id = fields.Many2one('res.country', 'Negara Asal')
    state = fields.Selection(STATES, 'Status', default='candidate', required=True, readonly=True, copy=False, tracking=True, index=True)
    active = fields.Boolean(default=True)
    product_ids = fields.One2many('product.template', 'pi_brand_id')
    product_count = fields.Integer('Jumlah Produk', compute='_compute_product_count')
    similar_ids = fields.Many2many('pi.brand', string='Merek Mirip', compute='_compute_similar_ids')
    merged_into_id = fields.Many2one('pi.brand', 'Digabung ke', readonly=True, copy=False, ondelete='restrict', index='btree_not_null')
    decision_note = fields.Text('Catatan Keputusan', copy=False)
    proposed_by = fields.Many2one('res.users', 'Pengusul', readonly=True, copy=False)
    decided_by = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True, copy=False)
    decided_at = fields.Datetime('Waktu Keputusan', readonly=True, copy=False)

    _name_key_unique = models.UniqueIndex("(name_key) WHERE state NOT IN ('merged', 'rejected')", 'Merek dengan nama ini sudah ada.')

    # ------------------------------------------------------------------ nama
    def _pi_terms(self):
        self.ensure_one()
        return [self.name, *split_terms(self.synonyms)]

    @api.depends('name', 'synonyms')
    def _compute_keys(self):
        for rec in self:
            keys = list(dict.fromkeys(filter(None, map(brand_key, rec._pi_terms()))))
            rec.name_key = brand_key(rec.name) or False
            rec.search_key = '|%s|' % '|'.join(keys) if keys else False

    @api.model
    def _same_terms(self, values, exclude=None):
        """Merek yang sudah memakai salah satu nama ini, termasuk yang diarsipkan."""
        found, Brand = self.sudo().browse(), self.sudo().with_context(active_test=False)
        for key in dict.fromkeys(filter(None, map(brand_key, values))):
            found |= Brand.search([('search_key', 'like', f'|{key}|'), ('state', 'not in', CLOSED), ('id', 'not in', exclude.ids if exclude else [])])
        return found

    @api.model
    def _find(self, text):
        return self._same_terms([text])[:1].with_env(self.env)

    def _check_terms(self, values, exclude=None):
        if not brand_key(values[0]):
            raise ValidationError(self.env._('Nama merek harus berisi huruf atau angka.'))
        same = self._same_terms(values, exclude)
        if same:
            raise ValidationError(self.env._('Merek ini sudah ada: %s. Pakai merek itu, atau tambahkan nama ini di "Nama Lain"-nya.',
                                             ', '.join(same[:3].mapped('name'))))

    @api.model
    def _similar(self, terms, exclude_ids=(), minimum=SIMILAR):
        """Merek lain yang namanya mirip, yang paling mirip lebih dulu."""
        terms = [t for t in terms if t]
        scored = []
        for brand in self.sudo().search([('state', 'not in', CLOSED), ('id', 'not in', list(exclude_ids))]):
            score = max((similarity(a, b) for a in terms for b in brand._pi_terms()), default=0)
            if score >= minimum:
                scored.append((-score, brand.id))
        return self.browse([bid for _score, bid in sorted(scored)[:5]])

    @api.depends('name', 'synonyms')
    def _compute_similar_ids(self):
        for rec in self:
            rec.similar_ids = self._similar(rec._pi_terms(), rec._origin.ids) if rec.name and rec.state not in CLOSED else False

    def _compute_product_count(self):
        groups = self.env['product.template'].sudo().with_context(active_test=False)._read_group(
            [('pi_brand_id', 'in', self.ids)], ['pi_brand_id'], ['__count'])
        counts = {brand.id: count for brand, count in groups}
        for rec in self:
            rec.product_count = counts.get(rec.id, 0)

    # ------------------------------------------------------------------ membuat dan mengubah
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not is_internal(self.env):
                for fname in PROTECTED:
                    vals.pop(fname, None)
                decides = self.env.user.has_group(PRODUCT_ADMIN) and not self.env.user._is_superuser()   # proses otomatis tidak mengesahkan
                vals['state'] = 'active' if decides else 'candidate'
                vals['proposed_by'] = self.env.uid
            vals['name'] = (vals.get('name') or '').strip()
        brands = self.browse()
        for vals in vals_list:      # satu per satu, supaya dua nama yang sama dalam satu impor juga ketahuan
            self._check_terms([vals['name'], *split_terms(vals.get('synonyms'))])
            brands |= super().create([vals])
        return brands

    @api.model
    def name_create(self, name):
        """Mengetik merek baru di produk. Yang sudah ada langsung dipakai; yang mirip dicek dulu di form lengkap."""
        brand = self._find(name)
        if not brand:
            similar = self._similar([name], minimum=TOO_SIMILAR)
            if similar:
                raise ValidationError(self.env._('Merek yang mirip sudah ada: %s. Pilih merek itu, atau lanjutkan di form bila memang berbeda.',
                                                 ', '.join(similar.sudo().mapped('name'))))
            brand = self.create({'name': name})
        return brand.id, brand.sudo().display_name

    @api.model
    def _ensure(self, text):
        """Merek untuk teks dari impor, tempelan, atau modul lain. Yang belum dikenal menjadi usulan. Teks tanpa huruf dan angka diabaikan."""
        if not brand_key(text):
            return self.browse()
        return self._find(text) or self.sudo().create({'name': text})

    def write(self, vals):
        if not is_internal(self.env):
            if PROTECTED & set(vals):
                raise AccessError(self.env._('Status merek diubah lewat tombolnya.'))
            if vals.get('active') and any(rec.state in CLOSED for rec in self):
                raise UserError(self.env._('Merek yang sudah digabung atau ditolak tidak bisa diaktifkan lagi. Buat merek baru bila memang perlu.'))
        if not {'name', 'synonyms'} & set(vals):
            return super().write(vals)
        self.check_access('write')
        for rec in self:
            values = dict(vals)
            if 'name' in vals:
                values['name'] = (vals['name'] or '').strip()
                old, synonyms = rec.name, vals.get('synonyms', rec.synonyms)
                if brand_key(old) not in map(brand_key, [values['name'], *split_terms(synonyms)]):
                    values['synonyms'] = '\n'.join(filter(None, [synonyms, old]))      # nama lama tetap menemukan merek ini
            self._check_terms([values.get('name', rec.name), *split_terms(values.get('synonyms', rec.synonyms))], exclude=rec)
            super(Brand, rec).write(values)
        return True

    # ------------------------------------------------------------------ keputusan
    def _check_admin(self):
        if not self.env.user.has_group(PRODUCT_ADMIN):
            raise AccessError(self.env._('Hanya Admin Produk yang memutuskan merek.'))

    def _decide(self, state, allowed, **values):
        self._check_admin()
        labels = dict(STATES)
        for rec in self:
            if rec.state not in allowed:
                raise UserError(self.env._('"%(b)s" berstatus %(s)s; tindakan ini tidak berlaku.', b=rec.name, s=labels[rec.state]))
            internal(rec).write({'state': state, 'decided_by': self.env.uid, 'decided_at': self.env.cr.now(), **values})
        return True

    def action_approve(self):
        return self._decide('active', ('candidate', 'discontinued'))

    def action_discontinue(self):
        return self._decide('discontinued', ('active',))

    def action_reject(self):
        self._check_admin()
        for rec in self:
            if not (rec.decision_note or '').strip():
                raise UserError(self.env._('Isi "Catatan Keputusan" supaya pengusul tahu alasannya, lalu klik "Tolak".'))
            if rec.product_count:
                raise UserError(self.env._('"%(b)s" masih dipakai %(n)s produk. Klik "Gabungkan Merek" untuk memindahkannya ke merek yang benar.',
                                           b=rec.name, n=rec.product_count))
        return self._decide('rejected', ('candidate',), active=False)

    def action_open_merge(self):
        self._check_admin()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Gabungkan Merek'), 'res_model': 'pi.brand.merge', 'view_mode': 'form',
                'target': 'new', 'context': {'default_brand_ids': [(6, 0, self.ids)]}}

    def action_open_products(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.name, 'res_model': 'product.template', 'view_mode': 'list,form',
                'domain': [('pi_brand_id', '=', self.id)], 'context': {'default_pi_brand_id': self.id}}

    # ------------------------------------------------------------------ penggabungan dan migrasi
    def _assign_products(self, product_ids):
        """Pasang merek ini langsung di database: ejaan yang dirapikan bukan perubahan spesifikasi, jadi revisi produk tidak naik."""
        self.ensure_one()
        if not product_ids:
            return
        products = self.env['product.template'].sudo().browse(product_ids)
        self.env.flush_all()
        self.env.cr.execute(SQL('UPDATE product_template SET pi_brand_id = %s WHERE id IN %s', self.id, tuple(product_ids)))
        products.invalidate_recordset(['pi_brand_id'])
        self.invalidate_recordset(['product_ids', 'product_count'])
        products.modified(['pi_brand_id'])
        self.env.flush_all()

    def _merge_into(self, target):
        """Gabungkan `self` ke `target`: produknya pindah, namanya menjadi "Nama Lain", lalu diarsipkan. Hak akses diperiksa pemanggilnya."""
        losers, target = (self - target).sudo(), target.sudo()
        if not target or not losers:
            raise UserError(self.env._('Pilih merek yang digabungkan dan merek lain yang dipertahankan.'))
        self.env.cr.execute(SQL('SELECT id FROM pi_brand WHERE id IN %s ORDER BY id FOR UPDATE', tuple((losers | target).ids)))
        closed = (losers | target).filtered(lambda b: b.state in CLOSED)
        if closed:
            raise UserError(self.env._('"%s" sudah pernah digabung atau ditolak.', closed[0].name))
        products = self.env['product.template'].sudo().with_context(active_test=False).search([('pi_brand_id', 'in', losers.ids)])
        terms, country = [t for b in losers for t in b._pi_terms()], losers.country_id[:1]
        previous = self.sudo().with_context(active_test=False).search([('merged_into_id', 'in', losers.ids)])
        decision = {'decided_by': self.env.uid, 'decided_at': self.env.cr.now()}
        internal(losers).write({'state': 'merged', 'active': False, 'merged_into_id': target.id, **decision})
        internal(previous).write({'merged_into_id': target.id})
        self.env.flush_all()
        known, extra = set(map(brand_key, target._pi_terms())), []
        for term in terms:
            if brand_key(term) not in known:
                known.add(brand_key(term))
                extra.append(term)
        values = {'active': True}
        if extra:
            values['synonyms'] = '\n'.join(filter(None, [target.synonyms, *extra]))
        if country and not target.country_id:
            values['country_id'] = country.id
        if target.state == 'candidate':
            values.update(state='active', **decision)
        internal(target).write(values)
        target._assign_products(products.ids)
        names = ', '.join(losers.mapped('name'))
        target.message_post(body=self.env._('%(names)s digabung ke merek ini oleh %(user)s; %(n)s produk ikut pindah.',
                                            names=names, user=self.env.user.name, n=len(products)), subtype_xmlid='mail.mt_note')
        for loser in losers:
            loser.message_post(body=self.env._('Digabung ke "%(b)s" oleh %(user)s.', b=target.name, user=self.env.user.name), subtype_xmlid='mail.mt_note')
        return len(products)

    @api.model
    def _link_existing_text(self):
        """Hubungkan teks merek yang sudah ada ke master. Aman diulang: hanya produk yang belum punya merek yang disentuh.
        Ejaan yang beda huruf besar, spasi, atau tanda baca menjadi satu merek; ejaan lain dibiarkan terpisah untuk digabung Admin Produk."""
        self.env.flush_all()
        self.env.cr.execute("SELECT id, pi_brand FROM product_template WHERE pi_brand_id IS NULL AND COALESCE(pi_brand, '') <> '' ORDER BY id")
        products, spellings = defaultdict(list), defaultdict(Counter)
        for product_id, text in self.env.cr.fetchall():
            if key := brand_key(text):
                products[key].append(product_id)
                spellings[key][text.strip()] += 1
        Brand = internal(self.sudo())
        for key, ids in products.items():
            name = spellings[key].most_common(1)[0][0]      # seri: yang paling dulu dipakai
            brand = Brand._find(name) or Brand.create({'name': name, 'state': 'active'})
            brand._assign_products(ids)
        return len(products)


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    pi_brand_id = fields.Many2one('pi.brand', 'Merek', index=True, ondelete='restrict',
                                  help='Ketik nama merek. Yang belum terdaftar langsung bisa dipakai sebagai usulan, lalu disahkan Admin Produk.')
    pi_brand = fields.Char('Nama Merek', compute='_compute_pi_brand', store=True, readonly=False, help='Mengikuti master Merek.')

    @api.depends('pi_brand_id.name')
    def _compute_pi_brand(self):
        for rec in self:
            if rec.pi_brand_id:
                rec.pi_brand = rec.pi_brand_id.sudo().name
            else:
                before = rec._origin.pi_brand_id.sudo().name
                rec.pi_brand = False if before and rec.pi_brand == before else rec.pi_brand

    def _pi_brand_terms(self):
        brand = self.sudo().pi_brand_id
        return brand._pi_terms() if brand else super()._pi_brand_terms()

    @api.model
    def _pi_brand_vals(self, vals):
        """Samakan `pi_brand_id` dan teksnya, dari mana pun nilainya datang (form, impor, atau modul lain)."""
        if vals.get('pi_brand_id'):
            vals['pi_brand'] = self.env['pi.brand'].sudo().browse(vals['pi_brand_id']).name
        elif vals.get('pi_brand'):
            brand = self.env['pi.brand']._ensure(vals['pi_brand']).sudo()
            vals.update(pi_brand_id=brand.id, pi_brand=brand.name or vals['pi_brand'])
        elif {'pi_brand', 'pi_brand_id'} & set(vals):
            vals.update(pi_brand_id=False, pi_brand=False)
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._pi_brand_vals(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._pi_brand_vals(dict(vals)) if {'pi_brand', 'pi_brand_id'} & set(vals) else vals)
