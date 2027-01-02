"""Pencarian produk yang memaafkan: tanda hubung, spasi, titik, urutan kata, sebutan lain, dan salah ketik.

`find_key` menyimpan semua yang biasa dicari orang (nama, merek, model, nomor part, kode, barcode, keterangan, tag) dalam dua bentuk: kata biasa dan
bentuk rapat ("MC-7825G" → "mc7825g"). Yang dicari diubah dengan cara yang sama, jadi penulisannya tidak perlu identik. Salah ketik baru dicoba bila
tidak ada yang cocok, supaya hasil yang pasti tidak tercampur yang mirip."""
import re

from odoo import api, fields, models, tools
from odoo.exceptions import ValidationError
from odoo.fields import Domain
from odoo.tools import SQL

from odoo.addons.clickerp_smartfill.lib.identifiers import compact, plain_text

TYPO = 0.5          # kemiripan kata paling rendah yang masih dianggap salah ketik
TYPO_LIMIT = 40
LONGEST = 200       # huruf yang dibaca dari kotak pencarian


def find_words(text):
    """'MC-7825G Moisture-Meter' → ['mc7825g', 'moisture', 'meter']: yang berangka dirapatkan, sisanya dipecah per kata."""
    out = []
    for piece in str(text or '')[:LONGEST].split():
        out += [compact(piece)] if re.search(r'\d', piece) else plain_text(piece).split()
    return [word for word in dict.fromkeys(out) if word]


class SearchSynonym(models.Model):
    _name = 'clickerp.search.synonym'
    _description = 'Sebutan yang Sama di Pencarian'
    _order = 'name'
    _clear_cache_name = 'default'
    _clear_cache_on_fields = {'name', 'active'}

    name = fields.Char('Sebutan yang Sama', required=True, help='Pisahkan dengan koma, misalnya: timbangan, neraca, balance, scale. Mencari salah satunya menemukan semuanya.')
    active = fields.Boolean('Aktif', default=True)

    def _terms(self):
        return [words for term in (self.name or '').split(',') if (words := tuple(plain_text(term).split()))]

    @api.constrains('name')
    def _check_name(self):
        for rec in self:
            if len(set(rec._terms())) < 2:
                raise ValidationError(self.env._('Tulis paling sedikit dua sebutan, dipisahkan koma.'))

    @api.model
    @tools.ormcache()
    def _groups(self):
        """((('jangka', 'sorong'), ('caliper',)), ...)"""
        return tuple(tuple(dict.fromkeys(rec._terms())) for rec in self.sudo().search([]))

    @api.model
    def _brand_groups(self):
        """Nama lain merek, bila master Merek terpasang."""
        if 'pi.brand' not in self.env:
            return ()
        return tuple(group for brand in self.env['pi.brand'].sudo().search([('synonyms', '!=', False)])
                     if len(group := tuple(dict.fromkeys(words for term in brand._pi_terms() if (words := tuple(plain_text(term).split()))))) > 1)

    @api.model
    def _expand(self, words):
        """Tiap bagian yang dicari menjadi pilihan-pilihan: [[('timbangan',), ('balance',)], [('digital',)]]."""
        table = {}
        for group in (*self._groups(), *self._brand_groups()):
            for term in group:
                table.setdefault(term, []).extend(other for other in group if other != term)
        longest, out, at = max(map(len, table), default=1), [], 0
        while at < len(words):
            for size in range(min(longest, len(words) - at), 0, -1):
                term = tuple(words[at:at + size])
                if term in table:
                    out.append([term, *table[term]])
                    break
            else:
                size, term = 1, (words[at],)
                out.append([term])
            at += size
        return out


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    find_key = fields.Char(compute='_compute_find_key', store=True, index='trigram', export_string_translation=False)
    find_text = fields.Char('Cari Pintar', compute='_compute_find_text', search='_search_find_text')

    @api.depends('name', 'pi_brand', 'pi_model', 'pi_part_number', 'pi_manufacturer_id.name', 'default_code', 'barcode', 'product_variant_ids.default_code', 'product_variant_ids.barcode',
                 'description_sale', 'product_tag_ids.name')
    def _compute_find_key(self):
        langs = {code for code, _name in self.env['res.lang'].get_installed()} | {'en_US'}
        for rec in self:
            names = {rec.with_context(lang=lang).name for lang in langs} | {rec.with_context(lang=lang).description_sale for lang in langs}
            codes = {rec.pi_model, rec.pi_part_number, rec.default_code, rec.barcode, *rec.product_variant_ids.mapped('default_code'), *rec.product_variant_ids.mapped('barcode')}
            texts = [text for text in (*names, *codes, *rec._pi_brand_terms(), rec.pi_manufacturer_id.name, *rec.product_tag_ids.mapped('name')) if text]
            words = dict.fromkeys(word for text in texts for word in plain_text(text).split())
            # bentuk rapat: seluruh nama dan kodenya, serta tiap potongan berangka di kalimatnya
            short = [text for text in (*(rec.with_context(lang=lang).name for lang in langs), *codes) if text]
            words.update(dict.fromkeys(filter(None, [*map(compact, short), *(word for text in texts for word in find_words(text))])))
            rec.find_key = f" {' '.join(sorted(words))} " if words else False

    def _compute_find_text(self):
        self.find_text = False

    def _search_find_text(self, operator, value):
        if operator not in ('ilike', 'like', '=', 'in'):
            return NotImplemented
        found = Domain.OR([self._find_domain(text) for text in (value if operator == 'in' else [value]) if text] or [Domain.FALSE])
        if not self.sudo().with_context(active_test=False).search_count(found, limit=1):
            found = Domain('id', 'in', [number for text in (value if operator == 'in' else [value]) if text for number in self._find_typos(text)])
        return found

    @api.model
    def _find_domain(self, text, path='find_key'):
        """Semua bagiannya ada, dengan urutan apa pun; atau bentuk rapatnya ada."""
        words = find_words(text)
        if not words:
            return Domain.FALSE
        has = lambda word: Domain(path, '=like', f'% {word}%' if len(word) < 3 else f'%{word}%')
        domain = Domain.AND([Domain.OR([Domain.AND([has(word) for word in term]) for term in choices]) for choices in self.env['clickerp.search.synonym']._expand(words)])
        whole = compact(text)
        if len(words) > 1 and len(whole) >= 4 and re.search(r'\d', whole):
            domain |= Domain(path, '=like', f'%{whole}%')
        return domain

    @api.model
    def _find_typos(self, text):
        """Nomor produk yang tiap katanya paling mirip. Kosong bila pg_trgm tidak terpasang."""
        words = [word for word in find_words(text) if len(word) >= 3]
        if not words or not self.env['partner.dedupe.service']._has_trgm():
            return []
        self.flush_model(['find_key'])
        cr = self.env.cr
        cr.execute("SELECT set_config('pg_trgm.word_similarity_threshold', %s, true)", [str(TYPO)])
        near = [SQL('word_similarity(%s, find_key)', word) for word in words]
        return [row[0] for row in self.env.execute_query(SQL(
            'SELECT id FROM product_template WHERE %s ORDER BY %s DESC, id LIMIT %s',
            SQL(' AND ').join(SQL('%s <%% find_key', word) for word in words), SQL(' + ').join(near), TYPO_LIMIT))]

    @api.model
    def name_search(self, name='', domain=None, operator='ilike', limit=100):
        found = self._find_ranked(name, domain, limit) if operator == 'ilike' else self.browse()
        if limit and len(found) >= limit:
            return [(rec.id, rec.display_name) for rec in found.sudo()]
        rest = super().name_search(name, domain, operator, limit)
        mine = set(found.ids)
        return ([(rec.id, rec.display_name) for rec in found.sudo()] + [row for row in rest if row[0] not in mine])[:limit or None]

    @api.model
    def _find_ranked(self, text, domain, limit):
        return _ranked(self, 'find_key', text, domain, limit)


class ProductProduct(models.Model):
    _inherit = 'product.product'

    find_text = fields.Char('Cari Pintar', related='product_tmpl_id.find_text')

    @api.model
    def _search_display_name(self, operator, value):
        """Juga dipakai saat mencari dokumen lewat barangnya, misalnya pesanan yang memuat suatu alat."""
        domain = super()._search_display_name(operator, value)
        if operator != 'ilike' or not isinstance(value, str) or not find_words(value):
            return domain
        templates = self.env['product.template'].with_context(active_test=False)
        return Domain(domain) | Domain('product_tmpl_id', 'in', templates._search(templates._find_domain(value)))

    @api.model
    def name_search(self, name='', domain=None, operator='ilike', limit=100):
        found = _ranked(self, 'product_tmpl_id.find_key', name, domain, limit) if operator == 'ilike' else self.browse()
        if limit and len(found) >= limit:
            return [(rec.id, rec.display_name) for rec in found.sudo()]
        rest = super().name_search(name, domain, operator, limit)
        mine = set(found.ids)
        return ([(rec.id, rec.display_name) for rec in found.sudo()] + [row for row in rest if row[0] not in mine])[:limit or None]


def _ranked(model, path, text, domain, limit):
    """Yang cocok, terurut: namanya persis itu, namanya berawalan itu, disebut di keterangannya, lalu yang paling mirip. Salah ketik hanya bila tidak ada yang cocok."""
    Template, words = model.env['product.template'], find_words(text)
    if not words:
        return model.browse()
    base = Domain(domain or Domain.TRUE)
    query = model._search(base & Template._find_domain(text, path))
    link = SQL('m.id') if model._name == 'product.template' else SQL('m.product_tmpl_id')
    whole, plain = compact(text), plain_text(text)
    pieces = list(dict.fromkeys([whole, *words, *(a + b for a, b in zip(words, words[1:]))]))      # "PAL 3 atago": namanya cukup sama dengan sebagian
    series = [word for word in pieces if re.search(r'\d', word) and len(word) >= 3] or [whole]
    title = SQL("regexp_replace(lower(coalesce(t.name->>'en_US', '')), '[^a-z0-9]', '', 'g')")
    close = SQL('similarity(coalesce(t.pi_search_text, %s), %s) DESC,', '', plain) if model.env['partner.dedupe.service']._has_trgm() else SQL()
    rows = model.env.execute_query(SQL(
        """SELECT m.id FROM %s m JOIN product_template t ON t.id = %s WHERE m.id IN %s
            ORDER BY CASE WHEN %s = ANY(%s) THEN 0 WHEN %s LIKE ANY(%s) THEN 1 WHEN t.find_key LIKE %s THEN 2 ELSE 3 END, %s length(t.find_key), m.id %s""",
        SQL.identifier(model._table), link, query.subselect(), title, pieces, title, [f'{word}%' for word in series], f'% {whole} %', close, SQL('LIMIT %s', limit) if limit else SQL()))
    if rows:
        return model.browse([row[0] for row in rows])
    typos = Template._find_typos(text)
    if not typos:
        return model.browse()
    found = model.search(base & Domain('id' if model._name == 'product.template' else 'product_tmpl_id', 'in', typos))
    place = {number: at for at, number in enumerate(typos)}
    return found.sorted(lambda rec: place[rec.id if model._name == 'product.template' else rec.product_tmpl_id.id])[:limit or None]
