import logging

from markupsafe import Markup, escape

from odoo import api, fields, models, tools
from odoo.exceptions import UserError, ValidationError
from odoo.tools import SQL, email_normalize

from ..services import normalizer as nz

_logger = logging.getLogger(__name__)

OVERRIDE_REASONS = [
    ('different_legal_entity', 'Badan hukum berbeda'),
    ('shared_office_phone', 'Telepon kantor bersama'),
    ('new_branch', 'Cabang baru'),
    ('shared_building', 'Gedung/lokasi bersama'),
    ('different_person_same_name', 'Orang berbeda, nama sama'),
    ('other', 'Lainnya'),
]
PLACE_PROVIDERS = [('google_places', 'Google Places'), ('osm_photon', 'OSM Photon'), ('manual', 'Manual')]
NIK_GROUPS = 'clickerp_partner_dedupe.group_partner_dedupe_manager,base.group_system'
# yang diperiksa ulang saat kontak lama diubah → bidang bayangan pembandingnya
CONTACT_KEYS = {'phone': 'phone_e164', 'email': 'email_normalized'}
# mengubah salah satunya bisa menyelesaikan (atau membatalkan) dugaan duplikat
MATCH_FIELDS = {'name', 'phone', 'email', 'vat', 'clickerp_nik', 'external_place_id', 'street', 'street2', 'zip', 'city', 'parent_id', 'is_company', 'active'}
# kolom yang memengaruhi bidang bayangan (dipakai backfill & pemicu)
SHADOW_FIELDS = ['name_normalized', 'entity_type', 'phone_e164', 'mobile_e164', 'email_normalized', 'email_domain',
                 'email_is_public_domain', 'npwp_normalized', 'nik_normalized', 'street_normalized', 'address_fingerprint']


class ResPartner(models.Model):
    _inherit = 'res.partner'

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """NIK juga ditampilkan modul pajak di samping NPWP; bila begitu, jangan ulangi di tab Identitas & Duplikat."""
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == 'form':
            nodes = arch.xpath("//field[@name='clickerp_nik']")
            for node in nodes[1:] if len(nodes) > 1 else []:
                if node.xpath("ancestor::page[@name='dedupe']"):
                    node.getparent().remove(node)
        return arch, view

    # ---- sumber baru (bukan turunan)
    nitku_code = fields.Char('NITKU', compute='_compute_nitku_code', inverse='_inverse_nitku_code', search='_search_nitku_code',
                             help='NPWP 16 digit + 6 digit nomor cabang (22 digit). Cukup ketik 6 digit terakhirnya. '
                                  'Nomor ini dipakai di e-Faktur untuk faktur yang ditujukan ke cabang ini.')
    clickerp_nik = fields.Char('NIK', copy=False, groups=NIK_GROUPS, help='16 digit. Hanya terlihat oleh Manajer Duplikat Kontak.')
    external_place_id = fields.Char('ID Tempat (Maps)', index='btree_not_null', copy=False,
                                    help='Satu-satunya data Maps yang boleh disimpan permanen (ID tempat).')
    external_place_provider = fields.Selection(PLACE_PROVIDERS, string='Sumber ID tempat', copy=False)
    duplicate_override_reason = fields.Selection(OVERRIDE_REASONS, string='Alasan tetap dibuat', copy=False)
    duplicate_override_note = fields.Text('Catatan override duplikat', copy=False)
    merged_into_id = fields.Many2one('res.partner', string='Digabung ke', index='btree_not_null', copy=False, readonly=True,
                                     ondelete='set null')
    partner_alias_ids = fields.One2many('partner.alias', 'partner_id', string='Alias', bypass_search_access=True)     # ikut dicari oleh siapa pun yang boleh mencari kontaknya

    # ---- bidang bayangan (turunan, hanya untuk pencocokan)
    name_normalized = fields.Char('Nama ternormalisasi', compute='_compute_dedupe_fields', store=True, readonly=True)
    entity_type = fields.Selection(nz.ENTITY_TYPES, string='Bentuk badan hukum', compute='_compute_dedupe_fields', store=True, readonly=True)
    phone_e164 = fields.Char('Telepon (E.164)', compute='_compute_dedupe_fields', store=True, readonly=True, index='btree_not_null')
    mobile_e164 = fields.Char('Seluler (E.164)', compute='_compute_dedupe_fields', store=True, readonly=True, index='btree_not_null')
    email_normalized = fields.Char('Email ternormalisasi', compute='_compute_dedupe_fields', store=True, readonly=True, index='btree_not_null')
    email_domain = fields.Char('Domain email', compute='_compute_dedupe_fields', store=True, readonly=True, index='btree_not_null')
    email_is_public_domain = fields.Boolean('Domain email publik', compute='_compute_dedupe_fields', store=True, readonly=True)
    npwp_normalized = fields.Char('NPWP ternormalisasi', compute='_compute_dedupe_fields', store=True, readonly=True, index='btree_not_null')
    nik_normalized = fields.Char('NIK ternormalisasi', compute='_compute_dedupe_fields', store=True, readonly=True,
                                 index='btree_not_null', groups=NIK_GROUPS)
    street_normalized = fields.Char('Jalan ternormalisasi', compute='_compute_dedupe_fields', store=True, readonly=True)
    address_fingerprint = fields.Char('Sidik jari alamat', compute='_compute_dedupe_fields', store=True, readonly=True, index='btree_not_null')

    # ------------------------------------------------------------------ turunan
    @api.depends('name', 'is_company', 'phone', 'email', 'vat', 'street', 'street2', 'zip', 'city', 'clickerp_nik', 'country_id.code')
    def _compute_dedupe_fields(self):
        P = self.env['ir.config_parameter'].sudo()
        publics = nz.parse_public_domains(P.get_str('clickerp_dedupe.public_email_domains'))
        default_region = (P.get_str('clickerp_dedupe.place_default_country') or 'ID').upper()
        for p in self:
            nn = nz.normalize_name_auto(p.name, p.is_company)
            p.name_normalized, p.entity_type = nn.name, nn.entity_type or False
            region = (p.country_id.code or default_region).upper()
            e164 = nz.normalize_phone_e164(p.phone, region)
            p.phone_e164 = e164 or False
            p.mobile_e164 = e164 if nz.phone_is_mobile_id(e164) else False
            em = nz.normalize_email(p.email, publics)
            p.email_normalized, p.email_domain, p.email_is_public_domain = em.email or False, em.domain or False, em.is_public
            p.npwp_normalized = nz.normalize_tax_id(p.vat) or False
            p.nik_normalized = nz.normalize_nik(p.sudo().clickerp_nik) or False
            p.street_normalized = nz.normalize_street(p.street, p.street2) or False
            p.address_fingerprint = nz.normalize_address_fingerprint(p.street, p.street2, p.zip, p.city) or False

    @api.depends('additional_identifiers', 'npwp_normalized')
    def _compute_nitku_code(self):
        """Hanya tampilan: nomor cabangnya disimpan sebagai identitas TKU, tempat yang sama dengan yang dibaca e-Faktur."""
        for p in self:
            branch = p._get_additional_identifier('ID_TKU')
            p.nitku_code = branch and (p.npwp_normalized.zfill(16) if p.npwp_normalized else '') + branch

    def _inverse_nitku_code(self):
        for p in self:
            raw = (p.nitku_code or '').strip()
            number = nz.digits(raw)
            if raw and len(number) not in (6, 22):
                raise ValidationError(self.env._('NITKU harus 22 digit, atau cukup 6 digit terakhirnya (diisi: %s).', raw))
            npwp = p.npwp_normalized or p.commercial_partner_id.npwp_normalized   # cabang baru belum menerima NPWP induknya
            npwp = npwp and npwp.zfill(16)
            if len(number) == 22 and npwp and number[:16] != npwp:
                raise ValidationError(self.env._('16 digit pertama NITKU %(nitku)s tidak sama dengan NPWP %(npwp)s. Periksa lagi nomornya.', nitku=raw, npwp=npwp))
            if len(number) == 22 and not npwp:
                p.vat = number[:16]
            p._set_additional_identifier('ID_TKU', number[-6:])

    def _search_nitku_code(self, operator, value):
        """Di SQL, karena dipanggil setiap kali kontak dibuat untuk mencari cabang dengan NPWP yang sama."""
        if operator not in ('in', 'ilike', 'like'):
            return NotImplemented
        self.env['res.partner'].flush_model(['additional_identifiers', 'npwp_normalized'])
        number = SQL("(CASE WHEN npwp_normalized <> '' THEN lpad(npwp_normalized, 16, '0') ELSE '' END || (additional_identifiers ->> 'ID_TKU'))")
        if operator == 'in':
            wanted = [nz.digits(v) for v in value if v]
            where = SQL('%s IN %s', number, tuple(wanted)) if wanted else SQL('FALSE')
            if False in value:
                where = SQL('(%s OR %s IS NULL)', where, number)
        else:
            where = SQL('%s LIKE %s', number, f'%{nz.digits(value) or value}%')
        return [('id', 'in', SQL('(SELECT id FROM res_partner WHERE %s)', where))]

    @api.model
    def _dedupe_backfill(self, batch_size=2000):
        """Hitung ulang SEMUA bidang bayangan (idempoten, hanya menulis kolom bayangan; tidak menyentuh field tampilan).
        Dipanggil hook instal, server action "Backfill Duplikat", dan tes."""
        Partner = self.sudo().with_context(active_test=False, prefetch_fields=False)
        ids = Partner.search([], order='id').ids
        for i in range(0, len(ids), batch_size):
            chunk = Partner.browse(ids[i:i + batch_size])
            for fname in SHADOW_FIELDS:
                self.env.add_to_compute(Partner._fields[fname], chunk)
            chunk.flush_recordset()
            chunk.invalidate_recordset()
        return len(ids)

    @api.model
    def action_dedupe_backfill(self):
        n = self._dedupe_backfill()
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.env._('Backfill selesai'), 'message': self.env._('%s kontak dihitung ulang.', n),
                           'type': 'success', 'sticky': False}}

    # --------------------------------------------------------------- hard block
    @api.constrains('vat', 'additional_identifiers', 'clickerp_nik', 'external_place_id', 'parent_id', 'active', 'company_id',
                    'duplicate_override_reason')
    def _check_dedupe_hard_block(self):
        if self.env.context.get('skip_dedupe_check'):
            return
        self.env['partner.dedupe.service']._check_hard_block(self)

    # ------------------------------------------------------------ soft enforce
    def _dedupe_enforce_context(self):
        ctx = self.env.context
        return bool(ctx.get('partner_dedupe_enforce') or ctx.get('import_file')) and not ctx.get('skip_dedupe_check')

    @api.model_create_multi
    def create(self, vals_list):
        enforce = self._dedupe_enforce_context()
        pending = []
        if enforce:
            svc = self.env['partner.dedupe.service']
            for vals in vals_list:
                cands = svc._candidates_for_vals(vals)
                svc._enforce_override(vals, cands)
                pending.append(cands)
        records = super().create(vals_list)
        if enforce:
            for rec, cands in zip(records, pending):
                if rec.duplicate_override_reason and cands:
                    rec._dedupe_log_override(cands)
        return records

    def write(self, vals):
        watched = [name for name in CONTACT_KEYS if name in vals] if self._dedupe_enforce_context() else []
        before = self._dedupe_contact_keys(watched)
        res = super().write(vals)
        if watched:
            self._dedupe_check_contact_change(before)
        if vals.get('duplicate_override_reason') and not self.env.context.get('skip_dedupe_check'):
            svc = self.env['partner.dedupe.service']
            for rec in self:
                cands = svc.find_candidates(rec._dedupe_payload(), exclude_id=rec.id, company_id=rec.company_id.id or None)
                if cands:
                    rec._dedupe_log_override(cands)
        if MATCH_FIELDS & set(vals) and not self.env.context.get('skip_dedupe_check'):
            Candidate = self.env['partner.duplicate.candidate'].sudo()
            Candidate.search([('status', '=', 'pending'), '|', ('partner_a_id', 'in', self.ids), ('partner_b_id', 'in', self.ids)], limit=50)._recheck()
        return res

    def action_dedupe_merge(self):
        """Menu Tindakan di daftar Kontak: gabungkan dua kontak yang dipilih."""
        Candidate = self.env['partner.duplicate.candidate']
        Candidate._check_manager()
        if len(self) != 2:
            raise UserError(self.env._('Pilih tepat dua kontak yang sama, lalu jalankan lagi.'))
        a, b = self.sorted('id')
        if blocker := Candidate._blocker(a, b):
            raise UserError(blocker)
        pair = Candidate.search([('partner_a_id', '=', a.id), ('partner_b_id', '=', b.id)], limit=1)
        return self.env['partner.safe.merge.wizard'].create({'candidate_id': pair.id, 'partner_a_id': a.id, 'partner_b_id': b.id})._reopen()

    def web_save(self, vals, specification, next_id=None):
        return super(ResPartner, self.with_context(partner_dedupe_enforce=True)).web_save(vals, specification, next_id=next_id)

    def web_save_multi(self, vals_list, specification):
        return super(ResPartner, self.with_context(partner_dedupe_enforce=True)).web_save_multi(vals_list, specification)

    # ---------------------------------------------- telepon/email kontak lama
    def _dedupe_contact_keys(self, names):
        return {rec.id: {name: rec.sudo()[CONTACT_KEYS[name]] for name in names} for rec in self} if names else {}

    def _dedupe_check_contact_change(self, before):
        """Telepon atau email yang baru diganti tidak boleh milik kontak lain tanpa alasan. Yang tidak berubah tidak diperiksa lagi, dan
        rekan satu perusahaan boleh memakai nomor yang sama. `before`: hasil `_dedupe_contact_keys` sebelum disimpan."""
        svc = self.env['partner.dedupe.service']
        if svc.get_config()['mode'] != 'require_reason':
            return
        for rec in self.sudo():
            changed = [name for name, old in before.get(rec.id, {}).items() if rec[CONTACT_KEYS[name]] and rec[CONTACT_KEYS[name]] != old]
            if not changed or rec.duplicate_override_reason:
                continue
            for name in changed:
                same = self.sudo().search([(CONTACT_KEYS[name], '=', rec[CONTACT_KEYS[name]]), ('id', '!=', rec.id), ('merged_into_id', '=', False)]
                                          + svc._company_domain(rec.company_id.id), limit=50)
                family = same.filtered(lambda p: p.commercial_partner_id == rec.commercial_partner_id)
                others = self.browse() if family else same[:3]   # nomor kantor yang sudah dipakai perusahaannya sendiri
                if others:
                    raise ValidationError(self.env._(
                        '%(field)s %(value)s sudah dipakai kontak lain: %(names)s. Periksa lagi isinya. Bila memang dipakai bersama, buka %(rec)s di aplikasi '
                        'Kontak, pilih "Alasan tetap dibuat" di tab Identitas & Duplikat, lalu simpan lagi.',
                        field=self.env._('Nomor telepon') if name == 'phone' else self.env._('Email'), value=rec[name],
                        names=', '.join(others.mapped('name')), rec=rec.name))

    def _dedupe_payload(self):
        self.ensure_one()
        return {
            'name': self.name, 'is_company': bool(self.is_company or self.entity_type), 'email': self.email, 'phone': self.phone, 'vat': self.vat,
            'street': self.street, 'street2': self.street2, 'zip': self.zip, 'city': self.city, 'parent_id': self.parent_id.id,
            'external_place_id': self.external_place_id, 'nitku_code': self.nitku_code,
            'nik': self.sudo().clickerp_nik if self.env.user.has_group('clickerp_partner_dedupe.group_partner_dedupe_manager') else '',
            'company_id': self.company_id.id or False,
        }

    def _dedupe_log_override(self, candidates):
        self.ensure_one()
        label = dict(self._fields['duplicate_override_reason'].selection).get(self.duplicate_override_reason, '')
        rows = Markup('').join(
            Markup('<li>%s <i>(skor %.2f, %s)</i></li>') % (c['name'], c['score'], ', '.join(c['matched_reasons']))
            for c in candidates[:10])
        body = Markup('<p><b>%s</b> %s</p>') % (self.env._('Dibuat meski ada kandidat duplikat — alasan:'), label)
        if self.duplicate_override_note:
            body += Markup('<p>%s</p>') % escape(self.duplicate_override_note)
        body += Markup('<ul>%s</ul>') % rows
        self.sudo().message_post(body=body, subtype_xmlid='mail.mt_note')

    # ---------------------------------------------------- gerbang jalur cepat
    @api.model
    def _dedupe_blockers(self, payload, exclude_ids=()):
        """Kandidat yang membuat jalur cepat harus berhenti: sinyal kuat/serupa, telepon/email/alias sama, atau nama persis sama."""
        svc = self.env['partner.dedupe.service']
        name = svc.normalize_payload(payload)['name_normalized']
        return [c for c in svc.find_candidates(payload, company_id=payload.get('company_id') or None)
                if c['partner_id'] not in exclude_ids
                and (c['match_level'] in ('exact', 'high', 'warn') or set(c['matched_reasons']) & {'phone', 'email', 'alias'}
                     or (name and self.sudo().browse(c['partner_id']).name_normalized == name))]

    @api.model
    def name_create(self, name):
        """Quick-create many2one. Bila mirip kontak yang ada, tolak: klien web lalu membuka form lengkap (ada Radar)."""
        ctx = self.env.context
        if not (self.env.su or ctx.get('dedupe_no_gate') or ctx.get('skip_dedupe_check') or ctx.get('import_file')):
            parsed, email = tools.parse_contact_from_email(name)
            blockers = self._dedupe_blockers({'name': parsed or email, 'email': email, 'is_company': bool(ctx.get('default_is_company'))})
            if blockers:
                raise ValidationError(self.env._('Kontak mirip sudah ada (%s). Pilih kontak itu, atau lanjutkan di form lengkap.',
                                                 ', '.join(c['name'] for c in blockers[:3])))
        return super().name_create(name)

    @api.model
    def find_or_create(self, email, assert_valid_email=False):
        # jalur sistem (surel masuk/pengikut): pencocokan email sudah dilakukan inti, jangan digagalkan gerbang
        partner = super(ResPartner, self.with_context(dedupe_no_gate=True)).find_or_create(email, assert_valid_email=assert_valid_email)
        return partner.with_env(self.env)

    @api.model
    def _clickerp_find_or_create(self, email, name=None, **vals):
        """Form publik: hanya email yang menautkan otomatis. Telepon/nama sama → kontak baru + antrean tinjauan duplikat."""
        normalized = email_normalize(email or '')
        if normalized and self.sudo().search_count([('email_normalized', '=', normalized)], limit=1):
            return super()._clickerp_find_or_create(email, name, **vals)
        partner = super()._clickerp_find_or_create(email, name, **vals)
        if partner:
            self.env['partner.duplicate.candidate'].sudo()._scan_partner(partner.sudo(), self.env['partner.dedupe.service'].sudo())
        return partner

    # --------------------------------------------------------------- unlink guard
    def _dedupe_transaction_counts(self):
        return self.env['partner.merge.log']._relation_counts(self)

    def unlink(self):
        if not self.env.context.get('partner_dedupe_allow_unlink'):
            for p in self:
                counts = p._dedupe_transaction_counts()
                used = {k: v for k, v in counts.items() if k in ('sale', 'purchase', 'invoice', 'payment', 'picking') and v}
                if used:
                    raise UserError(self.env._(
                        'Kontak "%(name)s" sudah bertransaksi (%(detail)s) dan tidak boleh dihapus. Arsipkan, atau gunakan Safe Merge.',
                        name=p.display_name, detail=', '.join(f'{k}: {v}' for k, v in used.items())))
        return super().unlink()
