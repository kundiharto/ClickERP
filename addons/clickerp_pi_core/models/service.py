"""SATU PINTU kelayakan penawaran (Spec §6). Modul lain memanggil ini; dilarang membuat aturan kedaluwarsa sendiri."""
import json
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_date

from .events import on_event
from .policy import REQUIREMENT_MAP, REQUIREMENTS
from .util import internal, pi_timezone, utc_to_local
from .validity import KINDS

LEGACY_CLAUSE = 'Harga dan ketersediaan akan dikonfirmasi ulang.'
NEXT_ACTIONS = {
    'R01': 'Selesaikan siklus produk (tinjauan, persetujuan, aktivasi).', 'R02': 'Hubungi Admin Produk tentang alasan blokir.',
    'R03': 'Minta Verifikator Teknis memeriksa produk.', 'R04': 'Buat versi penawaran lalu ajukan persetujuan harga.',
    'R05': 'Minta revalidasi agar harga jual baru disiapkan.', 'R06': 'Minta revalidasi agar penawaran produk diperbarui.',
    'R07': 'Minta kutipan terbaru ke pemasok.', 'R08': 'Perbarui analisis biaya.', 'R09': 'Isi ketentuan garansi pada versi baru.',
    'R10': 'Perbarui dokumen/sertifikat produk.', 'R11': 'Minta konfirmasi stok ke pemasok.',
    'R12': 'Minta konfirmasi waktu kirim.', 'R13': 'Perbarui ketentuan khusus lewat versi baru.',
    'R14': 'Naikkan harga atau siapkan versi harga baru yang disetujui.', 'R15': 'Lengkapi merek/model/deskripsi produk.',
}
CONTEXTS = ('quotation', 'confirm', 'crm', 'import', 'api', 'bulk', 'portal', 'manual')


class CommercialService(models.AbstractModel):
    _name = 'pi.commercial.service'
    _description = 'Layanan Kelayakan Komersial'

    # ------------------------------------------------------------------ API publik
    def _require_internal(self):
        if not (self.env.su or self.env.user._is_internal()):
            raise AccessError(self.env._('Layanan ini hanya untuk pengguna internal.'))

    @api.model
    def check_offer_eligibility(self, products, context='manual', at=None, for_update=False, price=None, qty=1.0, currency=None):
        """products: product.template/product.product (atau daftar id template). Mengembalikan {id_rekaman_masukan: hasil}.
        `at` hanya untuk simulasi; jalur penegakan tidak pernah mengisinya."""
        self._require_internal()
        records = products if isinstance(products, models.BaseModel) else self.env['product.template'].browse(products)
        return self._evaluate(records, context_label=context, at=at, for_update=for_update, price=price, qty=qty, currency=currency)

    @api.model
    def get_offer_version(self, product, at=None, scope='default'):
        self._require_internal()
        template = product if product._name == 'product.template' else product.product_tmpl_id
        offer = self.env['pi.offer'].sudo().search([('product_tmpl_id', '=', template.id), ('scope', '=', scope),
                                                    ('company_id', '=', self.env.company.id)], limit=1)
        version = offer._effective_version(at or self.env.cr.now()) if offer else self.env['pi.offer.version']
        return version.with_env(self.env) if version else None

    @api.model
    def validate_commercial_validity(self, product, at=None):
        """Status kedelapan jenis masa berlaku untuk tampilan."""
        self._require_internal()
        template = product if product._name == 'product.template' else product.product_tmpl_id
        now = at or self.env.cr.now()
        version = self.get_offer_version(template, at=now)
        validities = self.env['pi.validity'].sudo().search([('product_tmpl_id', '=', template.id), ('is_current', '=', True)])
        out = []
        for kind, label in KINDS:
            found = validities.filtered(lambda v: v.kind == kind and (
                v.target_model != 'pi.offer.version' or (version and v.target_id == version.id)))
            if not found:
                out.append({'kind': kind, 'label': label, 'status': 'missing', 'valid_until': None, 'validity_id': None})
            for v in found:
                out.append({'kind': kind, 'label': label, 'status': v._status_at(now), 'valid_until': v.valid_until,
                            'validity_id': v.id})
        return out

    @api.model
    def validate_selling_price(self, offer_version, price=None):
        self._require_internal()
        version = offer_version.sudo()
        result = self._evaluate(version.product_tmpl_id, price=price, currency=version.currency_id)[version.product_tmpl_id.id]
        codes = {r['code'] for r in result['reasons']}
        return not codes & {'R04', 'R05', 'R14'}

    @api.model
    def request_revalidation(self, target, reason, code=None, priority='0'):
        """Buat tugas revalidasi (idempoten: satu tugas terbuka per objek+kode)."""
        self._require_internal()
        if not (self.env.su or self.env.user.has_group('clickerp_pi_core.group_pi_user')
                or self.env.user.has_group('sales_team.group_sale_salesman')):
            raise AccessError(self.env._('Anda tidak berhak meminta revalidasi.'))
        target.check_access('read')
        target = target.sudo()
        code = code or 'pi.revalidation'
        Task = self.env['project.task'].sudo()
        existing = Task.search([('pi_origin_model', '=', target._name), ('pi_origin_id', '=', target.id),
                                ('pi_task_code', '=', code), ('state', 'not in', ['1_done', '1_canceled'])], limit=1)
        if existing:
            return existing
        responsible = self.env['res.users']
        if target._name == 'pi.validity':
            responsible = target.responsible_id
        elif target._name == 'product.template':
            responsible = target.pi_owner_id
        elif target._name == 'pi.offer.version':
            responsible = target.product_tmpl_id.pi_owner_id or target.submitter_id
        task = Task.create({
            'name': self.env._('Revalidasi komersial: %s', target.display_name),
            'project_id': self.env.ref('clickerp_pi_core.pi_project_revalidation').id,
            'description': reason, 'priority': priority, 'user_ids': [(6, 0, responsible.ids)],
            'pi_origin_model': target._name, 'pi_origin_id': target.id, 'pi_task_code': code})
        self.env['clickerp.domain.event']._emit('pi.revalidation.requested', target, {'task_id': task.id},
                                                key=f'pi.revalidation.requested:{task.id}')
        return task

    # ------------------------------------------------------------------ mesin evaluasi
    @api.model
    def _evaluate(self, records, context_label='manual', at=None, for_update=False, price=None, qty=1.0, currency=None):
        now = at or self.env.cr.now()  # satu `now` per transaksi
        results = {}
        for record in records:
            template = record.sudo() if record._name == 'product.template' else record.sudo().product_tmpl_id
            results[record.id] = self._evaluate_one(template, now, for_update, price, qty, currency)
        return results

    def _add(self, reasons, policies, code, message, validity=None):
        policy = policies.get(code)
        severity = policy.severity if policy else REQUIREMENT_MAP[code]['severity']
        if REQUIREMENT_MAP[code]['locked']:
            severity = 'block'
        if severity == 'ignore':
            return
        clause = False
        if severity == 'warn':
            clause = (policy and policy.required_clause) or {
                'R07': 'Dasar biaya sedang direvalidasi.', 'R08': 'Dasar biaya sedang direvalidasi.',
                'R11': 'Tergantung ketersediaan (subject to availability).', 'R12': 'Estimasi pengiriman dapat berubah.',
                'R15': 'Spesifikasi belum lengkap.'}.get(code, False)
        reasons.append({'code': code, 'severity': severity, 'message': (policy and policy.message_template) or message,
                        'required_clause': clause, 'validity_id': validity.id if validity else False,
                        'next_action': NEXT_ACTIONS[code]})

    def _result(self, now, status, reasons, version=None, max_until=None):
        clauses = [r['required_clause'] for r in reasons if r['required_clause']]
        return {
            'status': status, 'evaluated_at': now, 'offer_version_id': version.id if version else False,
            'offer_version_no': version.version_no if version else False, 'customer_quotation_max_valid_until': max_until,
            'reasons': reasons, 'clauses': list(dict.fromkeys(clauses)),
            'next_action': next((r['next_action'] for r in reasons if r['severity'] == 'block'),
                                reasons[0]['next_action'] if reasons else False),
        }

    def _evaluate_one(self, template, now, for_update, price, qty, currency):
        company = self.env.company
        if template.company_id:
            company = template.company_id
        policies = self.env['pi.eligibility.policy']._resolve(template.categ_id, company)
        reasons = []

        def add(code, message, validity=None):
            self._add(reasons, policies, code, message, validity)

        if template.pi_state != 'active':
            labels = dict(template._fields['pi_state'].selection)
            add('R01', f'Status produk "{labels[template.pi_state]}", bukan Aktif.')
        if template.pi_blocked:
            add('R02', f'Produk diblokir: {template.pi_block_reason or "tanpa alasan"}.')

        offer = self.env['pi.offer'].sudo().search([('product_tmpl_id', '=', template.id), ('scope', '=', 'default'),
                                                    ('company_id', '=', company.id)], limit=1)
        version = offer._effective_version(now) if offer else self.env['pi.offer.version']
        if not version:
            add('R04', 'Belum ada versi penawaran yang disetujui.')
            status = 'blocked' if any(r['code'] in ('R01', 'R02') for r in reasons) else 'no_offer'
            return self._result(now, status, reasons)
        if for_update:
            self.env.cr.execute('SELECT id FROM pi_offer_version WHERE id = %s FOR SHARE', [version.id])

        # Data lama (DK-14): bersyarat sampai tenggat; blokir dan status tetap berlaku.
        if version.legacy and version.legacy_deadline and now < version.legacy_deadline:
            if price is not None:
                self._check_price(add, policies, version, price, qty, currency, company, now)
            if not any(r['severity'] == 'block' for r in reasons):
                reasons.append({'code': 'LEGACY', 'severity': 'warn', 'validity_id': False, 'required_clause': LEGACY_CLAUSE,
                                'message': 'Data komersial lama belum divalidasi.',
                                'next_action': 'Validasi dengan membuat versi penawaran baru.'})
            status = 'blocked' if any(r['severity'] == 'block' for r in reasons) else 'conditional'
            return self._result(now, status, reasons, version, version.legacy_deadline)

        validities = {v.kind: v for v in version.validity_ids.filtered('is_current')}

        def usable(kind):
            v = validities.get(kind)
            return bool(v) and v._is_usable(now)

        def why(kind, label):
            v = validities.get(kind)
            if not v:
                return f'{label} belum dicatat.'
            state = v._status_at(now)
            tz = pi_timezone(self.env, company)
            last = utc_to_local(v.valid_until, tz)
            return {'expired': f'{label} berakhir {format_date(self.env, last.date(), date_format="d MMM yyyy")} {last.strftime("%H:%M")} {last.tzname()}.',
                    'revoked': f'{label} dicabut.', 'scheduled': f'{label} belum mulai berlaku.'}.get(state, f'{label} tidak berlaku.')

        if not self.env['pi.verification'].sudo().search([
                ('product_tmpl_id', '=', template.id), ('kind', '=', 'technical'), ('result', '!=', 'pending')],
                order='verified_at desc, id desc', limit=1).filtered(lambda v: v._is_valid_at(now)):
            add('R03', 'Verifikasi teknis belum lulus atau sudah kedaluwarsa.')
        request = version.approval_request_id
        if not request or request.state != 'approved' or request.forced:
            add('R04', 'Versi penawaran tidak punya persetujuan komersial yang sah.')
        if not usable('selling_price'):
            add('R05', why('selling_price', 'Harga jual'), validities.get('selling_price'))
        if not usable('product_offer'):
            add('R06', why('product_offer', 'Penawaran produk'), validities.get('product_offer'))
        if not usable('supplier_quotation'):
            add('R07', why('supplier_quotation', 'Kutipan pemasok'), validities.get('supplier_quotation'))
        if not usable('purchase_cost'):
            add('R08', why('purchase_cost', 'Biaya beli'), validities.get('purchase_cost'))
        if not (version.warranty_terms or version.warranty_months):
            add('R09', 'Ketentuan garansi belum diisi.')
        self._check_documents(add, template, now)
        if version.offer_kind == 'goods' and not usable('availability'):
            add('R11', why('availability', 'Konfirmasi ketersediaan'), validities.get('availability'))
        if not usable('lead_time'):
            add('R12', why('lead_time', 'Waktu mulai layanan' if version.offer_kind != 'goods' else 'Waktu kirim'),
                validities.get('lead_time'))
        if version.special_terms and not usable('special_terms'):
            add('R13', why('special_terms', 'Ketentuan khusus'), validities.get('special_terms'))
        self._check_price(add, policies, version, price, qty, currency, company, now)
        self._check_dossier_minimum(add, template)

        limits = [validities[k].valid_until for k in ('selling_price', 'product_offer') if k in validities]
        if version.special_terms and 'special_terms' in validities:
            limits.append(validities['special_terms'].valid_until)
        severities = {r['severity'] for r in reasons}
        status = 'blocked' if 'block' in severities else 'conditional' if 'warn' in severities else 'eligible'
        return self._result(now, status, reasons, version, min(limits) if limits else None)

    def _check_dossier_minimum(self, add, template):
        """R15: kelengkapan informasi minimum untuk ditawarkan. Modul dossier menambah pemeriksaan spesifikasi inti."""
        if not (template.name and template.uom_id and (template.pi_brand or template.pi_manufacturer_id or template.description_sale)):
            add('R15', 'Informasi produk belum lengkap (merek/produsen atau deskripsi).')

    def _check_price(self, add, policies, version, price, qty, currency, company, now):
        approved = version._unit_price_for(qty)
        if price is not None:
            amount = price
            if currency and currency != version.currency_id:
                amount = currency._convert(price, version.currency_id, company, now.date(), round=False)
            if version.currency_id.compare_amounts(amount, approved) < 0:
                add('R14', 'Harga di bawah harga jual yang disetujui.')
                return
        policy = policies.get('R14')
        floor = policy.margin_floor_pct if policy else 0.0
        if floor and version.sudo().purchase_cost:
            base = price if price is not None else approved
            if currency and price is not None and currency != version.currency_id:
                base = currency._convert(price, version.currency_id, company, now.date(), round=False)
            cost = version.sudo().purchase_cost * (version.sudo().fx_rate or 1.0)
            if not base or (base - cost) / base * 100 < floor:
                add('R14', 'Margin di bawah batas minimum yang ditetapkan.')

    def _check_documents(self, add, template, now):
        types = self.env['pi.product.document.type'].sudo().search([('required', '=', True)])
        chain, category = [], template.categ_id
        while category:
            chain.append(category.id)
            category = category.parent_id
        types = types.filtered(lambda t: not t.category_ids or set(t.category_ids.ids) & set(chain))
        if not types:
            return
        docs = self.env['clickerp.documents.document'].sudo().search([
            ('res_model', '=', 'product.template'), ('res_id', '=', template.id), ('pi_document_type_id', 'in', types.ids)])
        for doc_type in types:
            own = docs.filtered(lambda d: d.pi_document_type_id == doc_type)
            if doc_type.has_validity:
                validities = self.env['pi.validity'].sudo().search([
                    ('target_model', '=', 'clickerp.documents.document'), ('target_id', 'in', own.ids),
                    ('kind', '=', 'document'), ('is_current', '=', True)])
                own = own if any(v._is_usable(now) for v in validities) else own.browse()
            if not own:
                add('R10', f'Dokumen wajib "{doc_type.name}" belum ada atau sudah tidak berlaku.')

    # ------------------------------------------------------------------ data lama (DK-14)
    @api.model
    def _backfill_legacy(self, limit=None):
        """Idempoten: produk yang dapat dijual dan belum punya penawaran mendapat penawaran bersyarat sementara.
        Tidak mengubah data produk."""
        days = self.env['ir.config_parameter'].sudo().get_int('clickerp_pi.legacy_deadline_days') or 90
        deadline = self.env.cr.now() + timedelta(days=days)
        Offer = self.env['pi.offer'].sudo()
        covered = set(Offer.search([]).product_tmpl_id.ids)
        domain = [('sale_ok', '=', True), ('pi_state', '=', 'active'), ('id', 'not in', list(covered))]
        products = self.env['product.template'].sudo().search(domain, limit=limit)
        for product in products:
            company = product.company_id or self.env.company
            offer = Offer.create({'product_tmpl_id': product.id, 'company_id': company.id})
            version = internal(self.env['pi.offer.version'].sudo()).create({
                'offer_id': offer.id, 'selling_price': product.list_price, 'currency_id': company.currency_id.id,
                'purchase_cost': product.with_company(company).standard_price, 'cost_currency_id': company.currency_id.id,
                'offer_kind': 'service' if product.type == 'service' else 'goods',
                'legacy': True, 'legacy_deadline': deadline, 'state': 'active'})
            internal(offer).write({'active_version_id': version.id})
            internal(product).write({'pi_eligibility_status': 'conditional', 'pi_eligibility_checked_at': self.env.cr.now()})
        return len(products)

    # ------------------------------------------------------------------ penangan peristiwa
    @on_event('pi.validity.expiring')
    def _handle_validity_expiring(self, event, payload):
        validity = self.env['pi.validity'].sudo().browse(event.res_id).exists()
        if not validity or validity.renewal_rule != 'task':
            return
        days = payload.get('days')
        self.request_revalidation(validity, self.env._('Masa berlaku berakhir dalam %s hari atau kurang.', days),
                                  code=f'pi.validity:{validity.id}', priority='1' if days and days <= 7 else '0')

    @on_event('pi.validity.expired')
    def _handle_validity_expired(self, event, payload):
        validity = self.env['pi.validity'].sudo().browse(event.res_id).exists()
        if not validity:
            return
        task = self.request_revalidation(validity, self.env._('Masa berlaku sudah berakhir.'),
                                         code=f'pi.validity:{validity.id}', priority='1')
        task.sudo().priority = '1'
        validity.product_tmpl_id._pi_refresh_eligibility()


class ProjectTask(models.Model):
    _inherit = 'project.task'

    pi_origin_model = fields.Char('Asal (model)', copy=False, index=True)
    pi_origin_id = fields.Many2oneReference('Asal', model_field='pi_origin_model', copy=False)
    pi_task_code = fields.Char('Kode Tugas PI', copy=False)
