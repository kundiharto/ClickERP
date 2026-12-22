"""Isi cepat tanpa ketik ulang (standar ZERO-FRICTION DATA ENTRY).

Bentuk keluaran SEMUA hasil: {'value', 'source': rule|lookup|ai, 'confidence': high|medium|low}.
Berbasis aturan + pencarian internal; berjalan 100% tanpa kunci API AI. Versi sederhana ini sengaja seragam bentuk keluarannya
agar mudah dipindah ke fondasi bersama (SmartFillService) bila nanti ada di master.
Tidak pernah menimpa isian manual: dipakai hanya untuk kolom yang masih kosong, dan setiap nilai tercatat di `pi.creative.autofill`."""
import re
from datetime import date, timedelta

from odoo import api, fields, models

from .brief import PRICE_RE

MONTHS = {'januari': 1, 'februari': 2, 'maret': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'agustus': 8, 'september': 9,
          'oktober': 10, 'november': 11, 'desember': 12, 'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'jun': 6, 'jul': 7, 'agu': 8,
          'ags': 8, 'sep': 9, 'okt': 10, 'nov': 11, 'des': 12}
TYPE_WORDS = {
    'brochure_catalog': ('brosur', 'brochure', 'katalog', 'catalog', 'catalogue', 'leaflet'),
    'photo': ('foto', 'photo', 'fotografi', 'photoshoot'),
    'video': ('video', 'reels', 'shooting', 'tiktok', 'animasi'),
    'graphic': ('poster', 'banner', 'desain', 'design', 'grafis', 'flyer', 'spanduk', 'infografis'),
    'illustration': ('ilustrasi', 'illustration', 'gambar teknis'),
    'copy': ('copy', 'copywriting', 'artikel', 'caption', 'naskah', 'teks'),
}
URGENT = ('urgent', 'mendesak', 'segera', 'asap', 'secepatnya')


def item(value, source, confidence):
    return {'value': value, 'source': source, 'confidence': confidence}


class CreativeSmartFill(models.AbstractModel):
    _name = 'pi.creative.smartfill'
    _description = 'Isi Cepat Studio Kreatif (berbasis aturan)'

    @api.model
    def parse_text(self, text):
        """Teks tempelan (WA/email/catatan) → {kolom: {value, source, confidence}}. Tanpa AI."""
        text = (text or '').strip()[:5000]       # batas wajar; sisanya diabaikan
        text = text.replace('\t', ' | ')        # baris tempelan dari Excel: sel dipisah tanda |
        out = {}
        if not text:
            return out
        low = text.lower()
        # jenis materi: dihitung dari kata kunci; bentrok antarjenis → keyakinan rendah
        hits = {t: sum(len(re.findall(r'\b%s\b' % re.escape(w), low)) for w in words) for t, words in TYPE_WORDS.items()}
        found = {t: n for t, n in hits.items() if n}
        if found:
            best = max(found, key=found.get)
            out['type'] = item(best, 'rule', 'high' if len(found) == 1 else 'low')
        # prioritas
        if any(re.search(r'\b%s\b' % w, low) for w in URGENT):
            out['priority'] = item('2', 'rule', 'high')
        elif re.search(r'\bpenting\b', low):
            out['priority'] = item('1', 'rule', 'medium')
        # tenggat
        due = self._parse_date(low)
        if due:
            out['due_date'] = due
        # harga
        if PRICE_RE.search(text):
            out['includes_price'] = item(True, 'rule', 'high')
        # produk (pencarian internal)
        products = self._match_products(text)
        if products:
            out['products'] = products
        first = next((ln.strip() for ln in text.splitlines() if ln.strip()), '')
        out['title'] = item(first[:80], 'rule', 'medium' if len(first) <= 80 else 'low')
        out['key_message'] = item(text[:300], 'rule', 'low')
        out['references'] = item(text, 'rule', 'high')    # teks asli disimpan apa adanya
        return out

    @api.model
    def _parse_date(self, low):
        today = fields.Date.context_today(self)
        m = re.search(r'\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4}|\d{2})\b', low)
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            y += 2000 if y < 100 else 0
            try:
                return item(date(y, mo, d), 'rule', 'high')
            except ValueError:
                return None
        for word, days in (('besok', 1), ('lusa', 2), ('minggu depan', 7)):
            if re.search(r'\b%s\b' % word, low):
                return item(today + timedelta(days=days), 'rule', 'medium')
        m = re.search(r'\b(\d{1,2})\s+(%s)\w*\.?(?:\s+(\d{4}))?' % '|'.join(sorted(MONTHS, key=len, reverse=True)), low)
        if m:
            d, mo = int(m.group(1)), MONTHS[m.group(2)]
            year = int(m.group(3)) if m.group(3) else today.year
            try:
                value = date(year, mo, d)
            except ValueError:
                return None
            if not m.group(3) and value < today:
                value = date(year + 1, mo, d)
            return item(value, 'rule', 'high' if m.group(3) else 'medium')
        return None

    @api.model
    def _match_products(self, text):
        """Cocokkan produk dari kode/nomor part/model (tinggi), nama lengkap (tinggi), sebagian kata nama (rendah)."""
        Product = self.env['product.template']
        low = text.lower()
        tokens = {t for t in re.findall(r'[A-Za-z0-9][A-Za-z0-9\-/._]{2,}', text)}
        found = {}
        if tokens:
            for prod in Product.search(['|', '|', ('default_code', 'in', list(tokens)), ('pi_part_number', 'in', list(tokens)),
                                        ('pi_model', 'in', list(tokens))], limit=20):
                exact = {prod.default_code, prod.pi_part_number} & tokens
                found[prod.id] = item(prod.id, 'lookup', 'high' if exact else 'medium')
        words = sorted({w for w in re.findall(r'[a-z0-9]{5,}', low)}, key=len, reverse=True)[:8]
        if words:
            domain = ['|'] * (len(words) - 1) + [('name', 'ilike', w) for w in words]
            for prod in Product.search(domain, limit=40):
                if prod.id in found:
                    continue
                name = (prod.name or '').lower()
                if name and name in low:
                    found[prod.id] = item(prod.id, 'lookup', 'high')
                else:
                    pw = [w for w in re.findall(r'[a-z0-9]{3,}', name)]
                    share = sum(1 for w in pw if w in low) / (len(pw) or 1)
                    if share >= 0.5:
                        found[prod.id] = item(prod.id, 'lookup', 'low')
        return list(found.values())

    # ------------------------------------------------------------------ turunan dari produk (carry-over)
    @api.model
    def derive_brief(self, products):
        """Draf isi brief dari dossier produk: aplikasi → audiens, deskripsi penjualan → pesan, spesifikasi terverifikasi → klaim,
        aset disetujui → aset sumber. Tiap butir membawa sumber dan keyakinan."""
        products = products.sudo()
        out = {}
        industries = []
        for app in products.pi_application_ids:
            label = app.industry or app.name
            if label and label not in industries:
                industries.append(label)
        if industries:
            out['audience'] = item(', '.join(industries[:5]), 'lookup', 'medium')
        desc = next((p.description_sale for p in products if p.description_sale), '')
        if desc:
            out['key_message'] = item(desc[:300], 'lookup', 'medium' if len(products) == 1 else 'low')
        claims = []
        for spec in products.pi_spec_ids.filtered(lambda s: s.verified and s.filled):
            claims.append(item({'text': '%s: %s' % (spec.attribute_id.name, spec.display_value or ''),
                                'source': 'Spesifikasi terverifikasi (revisi %s)' % spec.product_tmpl_id.pi_spec_revision}, 'lookup', 'high'))
        if claims:
            out['claims'] = claims[:10]
        assets = self.env['clickerp.documents.document'].sudo().search(
            [('pi_product_ids', 'in', products.ids), ('pi_creative_state', '=', 'approved')], limit=10)
        if assets:
            out['source_assets'] = item(assets.ids, 'lookup', 'medium')
        return out


class CreativeAutofill(models.Model):
    _name = 'pi.creative.autofill'
    _description = 'Jejak Isian Otomatis Brief'
    _order = 'confidence desc, id'

    brief_id = fields.Many2one('pi.creative.brief', required=True, ondelete='cascade', index=True)
    field_label = fields.Char('Kolom', required=True)
    value = fields.Char('Nilai', required=True)
    source = fields.Selection([('rule', 'Aturan'), ('lookup', 'Data internal'), ('ai', 'AI')], 'Sumber', required=True)
    confidence = fields.Selection([('high', 'Tinggi'), ('medium', 'Sedang'), ('low', 'Rendah — periksa')], 'Keyakinan', required=True)
    company_id = fields.Many2one(related='brief_id.company_id', store=True)
