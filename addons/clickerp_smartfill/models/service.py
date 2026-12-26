"""SmartFillService — satu pintu isian cerdas (docs/STANDAR_ZERO_FRICTION.md).

Hierarki berurutan: derived/inherit → default/preset → lookup (internal dulu) → parse (aturan dulu, AI opsional) → manual.
Setiap keluaran: {value, source: rule|lookup|ai, confidence: high|medium|low}. Tidak pernah menulis ke rekaman dan tidak pernah
menimpa isian manual — penerapan hasil ada di `clickerp.smartfill.mixin`.
"""
import base64
import io
import json
import logging
import re

from odoo import api, models
from odoo.exceptions import UserError

from . import parsers
from .parsers import CONFIDENCES, SOURCES, hasil  # noqa: F401  (diekspor untuk modul lain)

_logger = logging.getLogger(__name__)

PROFILES = {}   # nama profil → fungsi(env, text, ctx) -> {'fields': {nama: hasil}, 'rows': [{'cells': {nama: hasil}, 'raw': str}]}
MAX_TEXT = 20000
MAX_FILE = 5 * 1024 * 1024


def smartfill_profile(name):
    """Daftarkan profil penguraian: `@smartfill_profile('pi.inquiry')`. Fungsi menerima (env, text, ctx) dan mengembalikan
    {'fields': {...}, 'rows': [...]}; semua nilai berbentuk `hasil(...)`."""
    def deco(fn):
        PROFILES[name] = fn
        return fn
    return deco


@smartfill_profile('contact')
def _profile_contact(env, text, ctx):
    return {'fields': parsers.parse_contact(text), 'rows': []}


@smartfill_profile('request_lines')
def _profile_request_lines(env, text, ctx):
    rows = []
    for row in parsers.parse_request_lines(text):
        cells = {k: row[k] for k in ('name', 'qty', 'uom_text', 'target_price') if row.get(k)}
        rows.append({'raw': row['raw'], 'cells': cells})
    return {'fields': {}, 'rows': rows}


class SmartFillService(models.AbstractModel):
    _name = 'clickerp.smartfill.service'
    _description = 'Layanan Isian Cerdas (SmartFill)'

    # ------------------------------------------------------------------ utilitas keluaran
    @api.model
    def result(self, value, source='rule', confidence='high', **extra):
        return hasil(value, source, confidence, **extra)

    @api.model
    def capabilities(self):
        """Dibaca UI: apakah AI opsional tersedia. Seluruh fitur lain selalu tersedia tanpa kunci AI."""
        return {'ai_enabled': self._ai_available(), 'profiles': sorted(PROFILES)}

    @api.model
    def _ai_available(self):
        icp = self.env['ir.config_parameter'].sudo()
        if not icp.get_bool('clickerp_smartfill.ai_fallback'):
            return False
        # Penyedia yang belum dikonfigurasi baru ketahuan saat dipanggil (clickerp.ai.service melempar UserError → _ai_parse menelannya,
        # hasil tetap berbasis aturan dengan pesan "AI opsional belum aktif"). Modul tidak boleh memanggil _get_provider langsung.
        return 'clickerp.ai.service' in self.env

    # ------------------------------------------------------------------ lookup internal
    @api.model
    def lookup_uom(self, text):
        """Teks satuan ("pcs", "kg") → uom.uom. Mengembalikan hasil atau None."""
        key = (text or '').strip().lower()
        if not key or 'uom.uom' not in self.env:
            return None
        canonical = parsers.UNIT_WORDS.get(key, key)
        # Kode baku ("Units") berbahasa Inggris; nama di layar bisa sudah diterjemahkan.
        Uom = self.env['uom.uom']
        uom = Uom.with_context(lang='en_US').search([('name', '=ilike', canonical)], limit=1) or \
            Uom.search([('name', '=ilike', key)], limit=1)
        uom = uom.with_env(self.env)
        if uom:
            return hasil(uom.id, 'lookup', 'high' if uom.name.lower() == key else 'medium', display=uom.display_name)
        return None

    @api.model
    def lookup_partner(self, name=None, email=None, phone=None, company_id=None):
        """Cari mitra yang sudah ada (internal). Memakai `partner.dedupe.service` bila modulnya terpasang.

        Keyakinan `low` berarti hanya dugaan (domain email sama atau nama mirip); pemanggil tetap menawarkan nama barunya."""
        Partner = self.env['res.partner']
        if 'partner.dedupe.service' in self.env:
            Dedupe = self.env['partner.dedupe.service']
            try:
                cands = Dedupe.find_candidates(
                    {'name': name or '', 'email': email, 'phone': phone, 'is_company': True},
                    company_id=company_id or self.env.company.id, limit=5)
            except Exception:  # noqa: BLE001
                cands = []
            if cands:
                top = cands[0]
                reasons = set(top.get('matched_reasons') or [])
                partner = Partner.browse(top['partner_id']).commercial_partner_id
                if reasons & {'email', 'phone', 'npwp'}:
                    conf = 'high' if len(cands) == 1 else 'medium'
                else:   # nama yang persis sama, dan hanya satu kontak yang memakainya
                    key = Dedupe.normalize_payload({'name': name or '', 'is_company': True})['name_normalized']
                    same = [c['partner_id'] for c in cands if key and Partner.sudo().browse(c['partner_id']).name_normalized == key]
                    conf = 'medium' if same == [top['partner_id']] else 'low'
                return hasil(partner.id, 'lookup', conf, display=partner.display_name, candidates=[
                    {'id': c['partner_id'], 'name': c.get('name'), 'reasons': c.get('matched_reasons') or []} for c in cands[:3]])
            return None
        domain = []
        if email:
            domain = [('email', '=ilike', email)]
        elif name:
            domain = [('name', '=ilike', name)]
        if not domain:
            return None
        partner = Partner.search(domain, limit=1)
        return hasil(partner.id, 'lookup', 'high' if email else 'medium', display=partner.display_name) if partner else None

    @api.model
    def quick_create_partner(self, vals, confirm_new=False):
        """Jalur cepat membuat mitra baru. WAJIB melewati gatekeeper anti-duplikat (`clickerp_partner_dedupe`).

        - Ada kandidat serupa dan `confirm_new` belum diberikan → tidak membuat apa pun; mengembalikan {'status': 'duplicates', 'candidates': [...]}.
        - Kandidat kuat (NPWP/NIK) tetap diblok oleh res.partner.create (HARD BLOCK) — galatnya diteruskan apa adanya.
        - Tanpa modul dedupe: tetap diperiksa pencocokan nama/email persis."""
        name = (vals.get('name') or '').strip()
        if not name:
            raise UserError(self.env._('Isi nama mitra lebih dulu, lalu klik "Buat".'))
        cands = []
        if 'partner.dedupe.service' in self.env:
            payload = {'name': name, 'email': vals.get('email'), 'phone': vals.get('phone'), 'is_company': vals.get('is_company', True),
                       'vat': vals.get('vat')}
            cands = [{'id': c['partner_id'], 'name': c.get('name'), 'reasons': c.get('matched_reasons') or []}
                     for c in self.env['partner.dedupe.service'].find_candidates(payload, company_id=self.env.company.id, limit=5)]
        else:
            found = self.env['res.partner'].search(['|', ('name', '=ilike', name), ('email', '=ilike', vals.get('email') or '-')], limit=5)
            cands = [{'id': p.id, 'name': p.display_name, 'reasons': ['name']} for p in found]
        if cands and not confirm_new:
            return {'status': 'duplicates', 'candidates': cands}
        partner = self.env['res.partner'].create(vals)
        return {'status': 'created', 'id': partner.id, 'display_name': partner.display_name}

    # ------------------------------------------------------------------ penguraian
    @api.model
    def parse_text(self, profile, text, use_ai=False, context=None):
        """Urai teks tempelan menurut `profile`. Mengembalikan:
        {'fields': {nama: hasil}, 'rows': [{'cells': {nama: hasil}, 'raw': str, 'low': bool}], 'ai_used': bool,
         'summary': {'rows': n, 'low': n}, 'warnings': [str]}.
        Aturan selalu dijalankan dulu; AI hanya bila `use_ai` (klik pengguna), diaktifkan admin, dan penyedia dikonfigurasi."""
        text = (text or '')[:MAX_TEXT]
        if profile not in PROFILES:
            raise UserError(self.env._('Profil isian "%s" tidak dikenal. Hubungi administrator.', profile))
        ctx = dict(context or {})
        out = PROFILES[profile](self.env, text, ctx) or {}
        res = {'fields': dict(out.get('fields') or {}), 'rows': list(out.get('rows') or []), 'ai_used': False, 'warnings': []}
        for fld in list(res['fields']):
            res['fields'][fld] = self._finalize(res['fields'][fld])
        if use_ai and not res['rows'] and not res['fields']:
            ai = self._ai_parse(profile, text, ctx)
            if ai:
                res['fields'].update(ai.get('fields') or {})
                res['rows'].extend(ai.get('rows') or [])
                res['ai_used'] = True
            else:
                res['warnings'].append(self.env._('AI opsional belum aktif atau tidak menemukan apa pun. Isi manual atau rapikan teksnya.'))
        elif not res['rows'] and not res['fields']:
            res['warnings'].append(self.env._('Tidak ada data yang dikenali. Coba tempel satu kebutuhan per baris, mis. "Pompa air 2 unit".'))
        for row in res['rows']:
            row['cells'] = {k: self._finalize(v) for k, v in row['cells'].items() if v}
            row['low'] = any(c['confidence'] == 'low' for c in row['cells'].values())
        res['summary'] = {'rows': len(res['rows']), 'low': sum(1 for r in res['rows'] if r['low']) +
                          sum(1 for f in res['fields'].values() if f['confidence'] == 'low')}
        return res

    @api.model
    def _finalize(self, item):
        """Lengkapi hasil: satuan teks → uom (lookup), dsb. dilakukan oleh profil; di sini hanya validasi kontrak."""
        if item['source'] not in SOURCES or item['confidence'] not in CONFIDENCES:
            raise UserError(self.env._('Penyedia isian mengembalikan hasil di luar kontrak (source/confidence).'))
        return item

    @api.model
    def parse_files(self, profile, files, use_ai=False, context=None):
        """Berkas yang dijatuhkan: `files` = [{name, mimetype, data(base64)}]. Teks diambil dari .txt/.csv/.eml dan PDF berteks;
        gambar/PDF pindaian hanya dilampirkan (OCR tidak termasuk lapisan aturan). Mengembalikan hasil parse_text + 'unreadable'."""
        texts, unreadable = [], []
        for f in files or []:
            raw = base64.b64decode(f.get('data') or '')
            if len(raw) > MAX_FILE:
                unreadable.append({'name': f.get('name'), 'reason': self.env._('Berkas lebih dari 5 MB.')})
                continue
            name = (f.get('name') or '').lower()
            mime = f.get('mimetype') or ''
            text = ''
            if name.endswith(('.txt', '.csv', '.tsv', '.eml')) or mime.startswith('text/'):
                text = raw.decode('utf-8', errors='replace')
            elif name.endswith('.pdf') or mime == 'application/pdf':
                text = self._pdf_text(raw)
            if text.strip():
                texts.append(text)
            else:
                unreadable.append({'name': f.get('name'), 'reason': self.env._(
                    'Tidak ada teks yang dapat dibaca otomatis (gambar atau PDF pindaian). Berkas tetap dilampirkan; isi data secara manual.')})
        res = self.parse_text(profile, '\n'.join(texts), use_ai=use_ai, context=context) if texts else {
            'fields': {}, 'rows': [], 'ai_used': False, 'warnings': [], 'summary': {'rows': 0, 'low': 0}}
        res['unreadable'] = unreadable
        return res

    @api.model
    def _pdf_text(self, raw):
        try:
            from odoo.tools.pdf import PdfFileReader  # noqa: PLC0415
            reader = PdfFileReader(io.BytesIO(raw))
            return '\n'.join((reader.pages[i].extract_text() or '') for i in range(min(len(reader.pages), 20)))
        except Exception:  # noqa: BLE001
            _logger.info('SmartFill: PDF tidak terbaca', exc_info=True)
            return ''

    @api.model
    def _ai_parse(self, profile, text, ctx):
        """Fallback AI opsional. Hasil SELALU keyakinan rendah (disorot) dan hanya usulan; AI tidak menulis rekaman."""
        if not self._ai_available():
            return None
        system = ('Anda mengekstrak data terstruktur dari pesan bisnis berbahasa Indonesia. Balas HANYA JSON: '
                  '{"fields": {"email_from": "...", "phone": "...", "customer_name": "..."}, '
                  '"rows": [{"name": "...", "qty": 1, "uom": "..."}]}. Jangan mengarang; kosongkan bila tidak ada.')
        try:
            data = self.env['clickerp.ai.service'].ask_json('smartfill.parse.' + profile, system, text[:6000], max_tokens=1500)
        except UserError as exc:
            _logger.info('SmartFill AI dilewati: %s', exc)
            return None
        fields_out = {k: hasil(str(v), 'ai', 'low') for k, v in (data.get('fields') or {}).items()
                      if v and k in ('email_from', 'phone', 'customer_name')}
        rows = []
        for r in (data.get('rows') or [])[:200]:
            if not isinstance(r, dict) or not r.get('name'):
                continue
            cells = {'name': hasil(str(r['name']), 'ai', 'low')}
            try:
                cells['qty'] = hasil(float(r.get('qty') or 1), 'ai', 'low')
            except (TypeError, ValueError):
                cells['qty'] = hasil(1.0, 'ai', 'low')
            if r.get('uom'):
                cells['uom_text'] = hasil(str(r['uom']), 'ai', 'low')
            rows.append({'raw': json.dumps(r, ensure_ascii=False), 'cells': cells})
        return {'fields': fields_out, 'rows': rows} if fields_out or rows else None

    # ------------------------------------------------------------------ satu isian: hierarki lengkap
    @api.model
    def suggest(self, model, field, values=None, text=None, profile=None, scope=None):
        """Satu isian lewat seluruh hierarki. Berhenti di tingkat pertama yang menghasilkan nilai.
        1 derived (`Model._zf_derive`) → 2 preset → 3 lookup (`Model._zf_lookup`) → 4 parse (profil + teks) → None (manual)."""
        values = values or {}
        Model = self.env[model]
        if hasattr(Model, '_zf_derive'):
            got = Model._zf_derive(field, values)
            if got is not None:
                return hasil(got, 'rule', 'high', via='derived')
        preset = self.env['clickerp.smartfill.preset'].resolve(model, scope or {}).get(field)
        if preset:
            return preset
        if hasattr(Model, '_zf_lookup'):
            got = Model._zf_lookup(field, values, text)
            if got:
                return got
        if profile and text:
            parsed = self.parse_text(profile, text)
            if field in parsed['fields']:
                return dict(parsed['fields'][field], via='parse')
        return None

    # ------------------------------------------------------------------ carry-over lampiran
    @api.model
    def copy_attachments(self, source, target):
        """Salin lampiran `source` ke `target` supaya berkas tidak diunggah ulang. Idempoten (nama + isi sama dilewati).
        Pemanggil wajib sudah boleh membaca `source`; penulisan memakai hak pengguna atas `target`."""
        if not source or not target:
            return self.env['ir.attachment']
        source.check_access('read')
        target.ensure_one()
        Att = self.env['ir.attachment'].sudo()
        domain = [('res_field', '=', False)]
        have = {(a.name, a.checksum) for a in Att.search(domain + [('res_model', '=', target._name), ('res_id', '=', target.id)])}
        made = self.env['ir.attachment']
        for att in Att.search(domain + [('res_model', '=', source._name), ('res_id', 'in', source.ids)], order='id'):
            if (att.name, att.checksum) in have:
                continue
            have.add((att.name, att.checksum))
            vals = {'name': att.name, 'res_model': target._name, 'res_id': target.id, 'mimetype': att.mimetype, 'type': att.type}
            vals.update({'url': att.url} if att.type == 'url' else {'raw': att.raw})
            made |= self.env['ir.attachment'].create(vals)
        return made

    @api.model
    def clean_name(self, text):
        return re.sub(r'\s+', ' ', text or '').strip()
