import difflib
import logging

from odoo import api, models
from odoo.exceptions import ValidationError

from ..services import normalizer as nz

_logger = logging.getLogger(__name__)

PARAM = 'clickerp_dedupe.'
STRONG = ('npwp', 'nik', 'maps')
REASON_LABELS = {'npwp': 'NPWP', 'nik': 'NIK', 'maps': 'Maps Pin', 'phone': 'Telepon', 'email': 'Email', 'domain': 'Domain',
                 'address': 'Alamat', 'name': 'Nama Mirip', 'alias': 'Alias', 'city': 'Kota', 'parent': 'Induk Sama', 'hierarchy': 'Hierarki'}
# tingkat kecocokan → keyakinan baku SmartFill
CONFIDENCE = {'exact': 'high', 'high': 'high', 'warn': 'medium', 'hierarchy': 'medium', 'low': 'low'}


class PartnerDedupeService(models.AbstractModel):
    _name = 'partner.dedupe.service'
    _description = 'Layanan anti-duplikat kontak (satu pintu: form, CRM, impor, staging)'

    # ------------------------------------------------------------------ konfigurasi
    @api.model
    def get_config(self):
        P = self.env['ir.config_parameter'].sudo()
        warn = min(max(P.get_float(PARAM + 'warn_threshold', 0.60), 0.05), 0.99)
        high = min(max(P.get_float(PARAM + 'high_threshold', 0.78), warn), 0.99)
        mode = P.get_str(PARAM + 'override_mode', 'require_reason')
        return {'warn': warn, 'high': high, 'mode': mode if mode in ('warn', 'require_reason') else 'require_reason',
                'public_domains': nz.parse_public_domains(P.get_str(PARAM + 'public_email_domains')),
                'default_country': (P.get_str(PARAM + 'place_default_country') or 'ID').upper()}

    @api.model
    def _has_trgm(self):
        self.env.cr.execute("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'")
        return bool(self.env.cr.fetchone())

    @api.model
    def _ensure_trgm_index(self):
        """Pasang pg_trgm lalu indeks GIN pada name_normalized. Gagal-izin → catat peringatan, mesin tetap jalan (fallback difflib)."""
        cr = self.env.cr
        try:
            with cr.savepoint():
                cr.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
        except Exception as e:  # noqa: BLE001
            _logger.warning('pg_trgm tidak dapat dipasang (%s); pencarian nama memakai fallback Python yang lebih lambat.', type(e).__name__)
            return False
        try:
            with cr.savepoint():
                cr.execute('CREATE INDEX IF NOT EXISTS res_partner_name_normalized_trgm_idx ON res_partner USING gin (name_normalized gin_trgm_ops)')
        except Exception as e:  # noqa: BLE001
            _logger.warning('Indeks GIN trigram gagal dibuat (%s).', type(e).__name__)
            return False
        return True

    # ----------------------------------------------------------------- normalisasi
    @api.model
    def normalize_payload(self, payload):
        cfg = self.get_config()
        is_company = bool(payload.get('is_company', payload.get('company_type') == 'company'))
        region = cfg['default_country']
        country = payload.get('country_id')
        if country:
            code = self.env['res.country'].browse(country).code if isinstance(country, int) else ''
            region = code or region
        name = payload.get('name') or ''
        nn = nz.normalize_name_auto(name, is_company)
        is_company = is_company or bool(nn.entity_type)
        e164 = nz.normalize_phone_e164(payload.get('phone'), region)
        mob = nz.normalize_phone_e164(payload.get('mobile'), region)
        em = nz.normalize_email(payload.get('email'), cfg['public_domains'])
        return {
            'is_company': is_company, 'name': name, 'name_normalized': nn.name, 'entity_type': nn.entity_type,
            'phone_e164': e164, 'mobile_e164': mob or (e164 if nz.phone_is_mobile_id(e164) else ''),
            'email_normalized': em.email, 'email_domain': em.domain, 'email_is_public': em.is_public,
            'npwp': nz.normalize_tax_id(payload.get('vat')), 'nik': nz.normalize_nik(payload.get('nik')),
            'nitku': nz.normalize_nitku(payload.get('nitku_code')),
            'fingerprint': nz.normalize_address_fingerprint(payload.get('street'), payload.get('street2'), payload.get('zip'), payload.get('city')),
            'city': nz._plain(payload.get('city')), 'place_id': (payload.get('external_place_id') or '').strip(),
            'parent_id': payload.get('parent_id') or False,
        }

    # ------------------------------------------------------------------ HARD BLOCK
    @api.model
    def _company_domain(self, company_id):
        return [('company_id', 'in', [False, company_id])] if company_id else []

    @api.model
    def _check_hard_block(self, partners):
        Partner = self.env['res.partner'].sudo()
        for p in partners.sudo().filtered('active'):
            cdom = self._company_domain(p.company_id.id)
            commercial = (not p.parent_id) or bool(p.nitku_code)
            if p.npwp_normalized and commercial:
                for o in Partner.search([('npwp_normalized', '=', p.npwp_normalized), ('id', '!=', p.id), '|',
                                         ('parent_id', '=', False), ('nitku_code', '!=', False)] + cdom, limit=20):
                    if self._branch_exempt(p, o):
                        continue
                    raise ValidationError(self.env._(
                        'NPWP %(npwp)s sudah dipakai kontak aktif "%(other)s". Satu NPWP hanya boleh satu kontak, kecuali cabang dengan NITKU berbeda di bawah induk yang sama.',
                        npwp=p.vat, other=o.display_name))
            nik = p.clickerp_nik and p.nik_normalized
            if nik:
                other = Partner.search([('nik_normalized', '=', nik), ('id', '!=', p.id)] + cdom, limit=1)
                if other:
                    raise ValidationError(self.env._('NIK sudah dipakai kontak aktif "%s".', other.display_name))
            if p.external_place_id and not p.parent_id and p.duplicate_override_reason not in ('shared_building', 'new_branch'):
                other = Partner.search([('external_place_id', '=', p.external_place_id), ('id', '!=', p.id),
                                        ('parent_id', '=', False)] + cdom, limit=1)
                if other:
                    raise ValidationError(self.env._(
                        'Lokasi Maps ini sudah dipakai kontak aktif "%s". Jika memang gedung bersama atau cabang baru, pilih alasan "Gedung/lokasi bersama" atau "Cabang baru", atau buat sebagai alamat di bawah kontak tersebut.',
                        other.display_name))

    @api.model
    def _branch_exempt(self, p, o):
        both = bool(p.nitku_code) and bool(o.nitku_code) and p.nitku_code != o.nitku_code
        if both and p.parent_id and p.parent_id == o.parent_id:
            return True  # saudara sama-sama cabang
        if p.parent_id == o and p.nitku_code and p.nitku_code != (o.nitku_code or ''):
            return True  # p cabang dari o
        if o.parent_id == p and o.nitku_code and o.nitku_code != (p.nitku_code or ''):
            return True
        return False

    # ----------------------------------------------------------------- SOFT WARNING
    @api.model
    def find_candidates(self, payload, exclude_id=None, company_id=None, limit=10):
        """Daftar kandidat duplikat. Tiap elemen: partner_id, name, is_company, parent_name, score, match_level, matched_reasons."""
        cfg = self.get_config()
        norm = self.normalize_payload(payload)
        company_id = company_id or payload.get('company_id') or self.env.company.id
        Partner = self.env['res.partner'].sudo()
        base = [('merged_into_id', '=', False)] + self._company_domain(company_id)
        if exclude_id:
            base.append(('id', '!=', exclude_id))
        hits = {}

        def hit(pid, reason, sim=0.0):
            h = hits.setdefault(pid, {'reasons': [], 'sim': 0.0, 'suggestion': ''})
            if reason not in h['reasons']:
                h['reasons'].append(reason)
            h['sim'] = max(h['sim'], sim)

        def exact(domain, reason):
            for r in Partner.search(base + domain, limit=50):
                hit(r.id, reason)

        if norm['npwp'] and (norm['parent_id'] is False or norm['nitku']):
            exact([('npwp_normalized', '=', norm['npwp'])], 'npwp')
        if norm['nik']:
            exact([('nik_normalized', '=', norm['nik'])], 'nik')
        if norm['place_id']:
            exact([('external_place_id', '=', norm['place_id']), ('parent_id', '=', False)], 'maps')
        for ph in {norm['phone_e164'], norm['mobile_e164']} - {''}:
            exact(['|', ('phone_e164', '=', ph), ('mobile_e164', '=', ph)], 'phone')
        if norm['email_normalized']:
            exact([('email_normalized', '=', norm['email_normalized'])], 'email')
        if norm['email_domain'] and not norm['email_is_public'] and norm['is_company']:
            exact([('email_domain', '=', norm['email_domain'])], 'domain')
        if norm['fingerprint']:
            exact([('address_fingerprint', '=', norm['fingerprint'])], 'address')
        self._alias_hits(norm, company_id, exclude_id, hit)
        if norm['name_normalized']:
            for pid, sim in self._name_similar(norm, company_id, exclude_id, cfg):
                hit(pid, 'name', sim)
        self._hierarchy_hits(payload, norm, company_id, exclude_id, cfg, hits, hit)

        for pid in self._linked_family(payload.get('linked_partner_id')):
            hits.pop(pid, None)
        if not hits:
            return []
        partners = {p.id: p for p in Partner.browse(list(hits)).exists()}
        out = []
        for pid, h in hits.items():
            p = partners.get(pid)
            if not p:
                continue
            colleagues = self._family_reasons(norm, p, exclude_id, h['reasons'])
            reasons = list(h['reasons'])
            if not reasons:
                continue
            score = h['sim']
            # sinyal eksak punya skor dasar sendiri; tiap sinyal tambahan menaikkan skor
            signals = {'phone': 0.65, 'email': 0.75, 'address': 0.62, 'domain': 0.30, 'alias': 0.85}
            present = [r for r in reasons if r in signals]
            if present:
                score = max([score] + [signals[r] for r in present])
                extra = len(present) - 1 + (1 if h['sim'] >= cfg['warn'] else 0)
                score += 0.12 * max(extra, 0)
            if not norm['is_company']:
                if not colleagues and norm['city'] and p.city and nz._plain(p.city) == norm['city']:
                    reasons.append('city'); score += 0.15
                if not colleagues and norm['parent_id'] and p.parent_id.id == norm['parent_id']:
                    reasons.append('parent'); score += 0.20
                if reasons == ['name'] or set(reasons) <= {'name'}:
                    score = min(score, cfg['warn'] - 0.05)  # nama saja = peringatan ringan
            if 'maps' in reasons:
                score = max(score, 0.95)
            if 'npwp' in reasons or 'nik' in reasons:
                score = 1.0
            if set(reasons) == {'domain'}:
                score = min(score, 0.5)
            if 'hierarchy' in reasons:
                score = max(score, 0.7)
            score = round(min(score, 1.0), 3)
            if set(reasons) & set(STRONG):
                level = 'exact'
            elif set(reasons) == {'hierarchy'}:
                level = 'hierarchy'
            elif score >= cfg['high']:
                level = 'high'
            elif score >= cfg['warn']:
                level = 'warn'
            else:
                level = 'low'
            out.append({'partner_id': pid, 'name': p.display_name if not p.parent_id else p.name, 'is_company': p.is_company,
                        'parent_name': p.parent_id.name or '', 'score': score, 'match_level': level,
                        'matched_reasons': reasons, 'suggestion': h['suggestion'], 'source': 'lookup', 'confidence': CONFIDENCE[level],
                        'reason_labels': [REASON_LABELS.get(r, r) for r in reasons]})
        out.sort(key=lambda c: (-c['score'], c['partner_id']))
        return out[:limit]

    @api.model
    def _family_reasons(self, norm, partner, exclude_id, reasons):
        """Orang-orang di satu perusahaan wajar memakai alamat, telepon kantor, dan email umum yang sama. Tanda itu dibuang dari `reasons`.
        Yang tetap dihitung: nama mirip, ponsel pribadi, dan email pribadi. → benar bila keduanya rekan satu perusahaan."""
        person = not (partner.is_company or partner.entity_type)
        if not norm['is_company'] and norm['parent_id'] == partner.id or person and exclude_id and partner.parent_id.id == exclude_id:
            reasons[:] = [r for r in reasons if r not in ('address', 'phone', 'email', 'domain')]
            return False
        if norm['is_company'] or not person or not norm['parent_id'] or partner.parent_id.id != norm['parent_id']:
            return False
        office = partner.parent_id
        shared = {'address', 'domain'}
        if not norm['mobile_e164'] or norm['mobile_e164'] in (office.mobile_e164, *office._all_phones()):
            shared.add('phone')
        if norm['email_normalized'] and norm['email_normalized'] in (office.email_normalized, *office.reach_ids.filtered(lambda a: a.kind == 'email').mapped('value_normalized')):
            shared.add('email')
        reasons[:] = [r for r in reasons if r not in shared]
        return True

    @api.model
    def _alias_hits(self, norm, company_id, exclude_id, hit):
        Alias = self.env['partner.alias'].sudo()
        conds = []
        if norm['name_normalized']:
            conds.append([('kind', '=', 'name'), ('value_normalized', '=', norm['name_normalized'])])
        for ph in {norm['phone_e164'], norm['mobile_e164']} - {''}:
            conds.append([('kind', '=', 'phone'), ('value_normalized', '=', ph)])
        if norm['email_normalized']:
            conds.append([('kind', '=', 'email'), ('value_normalized', '=', norm['email_normalized'])])
        if norm['place_id']:
            conds.append([('kind', '=', 'place'), ('value_normalized', '=', norm['place_id'])])
        for dom in conds:
            for a in Alias.search(dom + self._company_domain(company_id), limit=20):
                if a.partner_id.id != exclude_id and a.partner_id.active and not a.partner_id.merged_into_id:
                    # Nomor atau email yang memang dipakai kontak itu sekarang diperlakukan sama dengan nomor utamanya, bukan sebagai sisa penggabungan.
                    hit(a.partner_id.id, a.kind if a.use else 'alias')

    @api.model
    def _name_similar(self, norm, company_id, exclude_id, cfg, text=None, is_company=None):
        """(partner_id, similarity) dengan pg_trgm; fallback difflib bila ekstensi tidak ada."""
        text = norm['name_normalized'] if text is None else text
        is_company = norm['is_company'] if is_company is None else is_company
        cr = self.env.cr
        self.env['res.partner'].flush_model(['name_normalized', 'active', 'merged_into_id', 'company_id', 'is_company'])
        if self._has_trgm():
            cr.execute("SELECT set_config('pg_trgm.similarity_threshold', %s, true)", [str(cfg['warn'])])
            cr.execute("""
                SELECT id, similarity(name_normalized, %s) AS s FROM res_partner
                 WHERE name_normalized %% %s AND active AND merged_into_id IS NULL
                   AND (%s::int IS NULL OR company_id IS NULL OR company_id = %s::int)
                   AND (%s::int IS NULL OR id != %s::int)
                 ORDER BY s DESC LIMIT 30""", [text, text, company_id or None, company_id or None,
                                              exclude_id or None, exclude_id or None])
            return [(pid, float(s)) for pid, s in cr.fetchall()]
        first = text.split()[0] if text else ''
        if not first:
            return []
        recs = self.env['res.partner'].sudo().search([('name_normalized', 'ilike', first[:3]),
                                                       ('merged_into_id', '=', False)] + self._company_domain(company_id)
                                                      + ([('id', '!=', exclude_id)] if exclude_id else []), limit=500)
        res = [(r.id, difflib.SequenceMatcher(None, text, r.name_normalized or '').ratio()) for r in recs]
        return sorted([x for x in res if x[1] >= cfg['warn']], key=lambda x: -x[1])[:30]

    @api.model
    def _linked_family(self, partner_id):
        """Kontak yang sudah dipilih di dokumen beserta induknya: itu pelanggannya sendiri, bukan duplikat."""
        partner = self.env['res.partner'].sudo().browse(partner_id if isinstance(partner_id, int) and partner_id > 0 else ()).exists()
        ids = set()
        while partner and partner.id not in ids:
            ids.add(partner.id)
            partner = partner.parent_id
        return ids

    @api.model
    def _hierarchy_hits(self, payload, norm, company_id, exclude_id, cfg, hits, hit):
        hint = nz.parse_hierarchy_hint(payload.get('name'))
        if not hint:
            return
        base = nz.normalize_company_name(hint.base)
        if not base.name:
            return
        found = {}
        Partner = self.env['res.partner'].sudo()
        dom = [('merged_into_id', '=', False), ('parent_id', '=', False)] + self._company_domain(company_id)
        if exclude_id:
            dom.append(('id', '!=', exclude_id))
        for r in Partner.search(dom + [('name_normalized', '=', base.name)], limit=5):
            found[r.id] = 1.0
        if not found:
            for pid, sim in self._name_similar(norm, company_id, exclude_id, {**cfg, 'warn': cfg['high']}, text=base.name, is_company=True):
                found[pid] = sim
        for pid, sim in found.items():
            hit(pid, 'hierarchy', sim)
            hits[pid]['suggestion'] = 'branch' if hint.kind == 'branch' else 'contact'

    # --------------------------------------------------------- jalur staging/impor
    @api.model
    def evaluate_incoming_partner(self, payload):
        """Untuk staging/impor/webhook/WhatsApp → exact_match | review_required | safe_to_create (+ kandidat)."""
        cands = self.find_candidates(payload, exclude_id=payload.get('exclude_id'), company_id=payload.get('company_id'), limit=10)
        decision = 'safe_to_create'
        best = cands[0] if cands else None
        if any(c['match_level'] == 'exact' for c in cands) or (best and best['score'] >= 0.95):
            decision = 'exact_match'
        elif any(c['match_level'] in ('high', 'warn') or set(c['matched_reasons']) & {'phone', 'email', 'address', 'alias'} for c in cands):
            decision = 'review_required'
        return {'decision': decision, 'best_partner_id': best['partner_id'] if best and decision != 'safe_to_create' else False,
                'candidates': cands}

    # ---------------------------------------------------------------- penegakan
    @api.model
    def _candidates_for_vals(self, vals):
        payload = {k: vals.get(k) for k in ('name', 'is_company', 'company_type', 'email', 'phone', 'vat', 'street', 'street2', 'zip',
                                            'city', 'parent_id', 'external_place_id', 'nitku_code', 'country_id')}
        payload['nik'] = vals.get('clickerp_nik')
        payload['company_id'] = vals.get('company_id') or False
        if not payload.get('name'):
            return []
        return self.find_candidates(payload, company_id=payload['company_id'] or None)

    @api.model
    def _enforce_override(self, vals, candidates):
        cfg = self.get_config()
        if cfg['mode'] != 'require_reason':
            return
        blocking = [c for c in candidates if c['match_level'] in ('high', 'warn')]
        if blocking and not vals.get('duplicate_override_reason'):
            names = ', '.join(c['name'] for c in blocking[:3])
            raise ValidationError(self.env._(
                'Kontak mirip sudah ada (%s). Pilih "Alasan tetap dibuat" atau gunakan kontak yang ada.', names))
        if vals.get('duplicate_override_reason') == 'other' and not (vals.get('duplicate_override_note') or '').strip() and blocking:
            raise ValidationError(self.env._('Alasan "Lainnya" wajib disertai catatan.'))
