from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.clickerp_guide.navigation import guide_error

from .util import brand_key, compact, internal, is_internal

BLOCKED_STATES = ('candidate', 'under_review')
PI_STATES = [('candidate', 'Kandidat'), ('under_review', 'Ditinjau'), ('approved', 'Disetujui'), ('active', 'Aktif'),
             ('discontinued', 'Dihentikan'), ('archived', 'Diarsipkan')]
ELIGIBILITY = [('eligible', 'Siap Ditawarkan'), ('conditional', 'Bersyarat'), ('blocked', 'Diblokir'),
               ('no_offer', 'Belum Ada Penawaran')]
SPEC_FIELDS = {'pi_brand', 'pi_model', 'pi_part_number', 'pi_manufacturer_id', 'description_sale'}
PRODUCT_ADMIN = 'clickerp_pi_core.group_pi_product_admin'
IDENTITY_FIELDS = {'pi_part_number', 'pi_brand', 'pi_model', 'default_code'}
CREATE_GROUP = 'clickerp_pi_core.group_pi_create_product'


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    pi_state = fields.Selection(PI_STATES, 'Status Master', default='active', required=True, index=True, tracking=True, copy=False,
                                help='Siklus hidup produk. Berbeda dengan Kelayakan Penawaran (boleh ditawarkan atau tidak).')
    pi_blocked = fields.Boolean('Diblokir (Keselamatan/Recall)', tracking=True, copy=False,
                                help='Menghentikan seluruh penawaran produk ini seketika, apa pun status lainnya.')
    pi_block_reason = fields.Text('Alasan Blokir', copy=False)
    pi_manufacturer_id = fields.Many2one('pi.manufacturer', 'Produsen', ondelete='set null')
    pi_brand = fields.Char('Merek')
    pi_model = fields.Char('Model / Tipe')
    pi_part_number = fields.Char('Nomor Part', index=True)
    pi_part_compact = fields.Char(compute='_compute_pi_identity', store=True, index=True)
    pi_model_key = fields.Char(compute='_compute_pi_identity', store=True, index=True)
    pi_duplicate_reason = fields.Char('Alasan Bukan Produk Ganda', copy=False, tracking=True,
                                      help='Isi hanya bila produk ini memang berbeda dari produk yang nomor part, '
                                           'merek + model, atau kodenya sama.')
    pi_owner_id = fields.Many2one('res.users', 'Penanggung Jawab Produk', domain=[('share', '=', False)])
    pi_eligibility_status = fields.Selection(ELIGIBILITY, 'Kelayakan Penawaran', readonly=True, copy=False, index=True,
                                             help='Ringkasan terakhir (dapat tertinggal). Saat transaksi selalu dihitung ulang.')
    pi_eligibility_checked_at = fields.Datetime('Kelayakan Diperiksa', readonly=True, copy=False)
    pi_spec_revision = fields.Integer('Revisi Spesifikasi', default=1, readonly=True, copy=False)
    pi_offer_count = fields.Integer(compute='_compute_pi_counts')

    def _compute_pi_counts(self):
        for rec in self:
            rec.pi_offer_count = self.env['pi.offer'].search_count([('product_tmpl_id', '=', rec.id)]) \
                if rec.id and self.env['pi.offer'].has_access('read') else 0

    @api.depends('pi_part_number', 'pi_brand', 'pi_model')
    def _compute_pi_identity(self):
        for rec in self:
            rec.pi_part_compact = compact(rec.pi_part_number) or False
            brand, model = compact(rec.pi_brand), compact(rec.pi_model)
            rec.pi_model_key = f'{brand}|{model}' if brand and model else False

    def _pi_brand_terms(self):
        """Semua nama yang menunjuk merek produk ini. Diperluas oleh master Merek dengan nama lainnya."""
        self.ensure_one()
        return [self.pi_brand] if self.pi_brand else []

    def _pi_brand_keys(self):
        return set(filter(None, map(brand_key, self._pi_brand_terms())))

    # ------------------------------------------------------------------ gerbang produk ganda
    @api.model
    def _pi_duplicates(self, vals, exclude_ids=()):
        """Produk (termasuk arsip) yang identitasnya sama persis: nomor part, merek + model, atau kode internal."""
        Product = self.sudo().with_context(active_test=False)
        base = [('id', 'not in', list(exclude_ids))]
        part, brand, model = (compact(vals.get(k)) for k in ('pi_part_number', 'pi_brand', 'pi_model'))
        found = Product.browse()
        if len(part) >= 4:
            found |= Product.search(base + [('pi_part_compact', '=', part)], limit=10).filtered(
                lambda p: not brand or not compact(p.pi_brand) or compact(p.pi_brand) == brand)
        if brand and model:
            found |= Product.search(base + [('pi_model_key', '=', f'{brand}|{model}')], limit=10)
        code = (vals.get('default_code') or '').strip()
        if code:
            found |= Product.search(base + [('default_code', '=ilike', code.replace('\\', '\\\\').replace('_', '\\_').replace('%', '\\%'))], limit=10)
        return found

    def _pi_block_duplicate(self, vals, exclude_ids=()):
        found = self._pi_duplicates(vals, exclude_ids)
        if found:
            raise ValidationError(self.env._(
                'Produk yang sama sudah ada: %s. Pakai produk itu, atau bila memang berbeda, isi "Alasan Bukan Produk Ganda" '
                'di tab Product Intelligence.', ', '.join(found[:3].mapped('display_name'))))

    def _pi_gate_off(self):
        return self.env.su or self.env.context.get('pi_no_dedupe')

    @api.model
    def name_create(self, name):
        """Quick-create dari many2one. Bila mirip produk yang ada, tolak: klien web lalu membuka form lengkap."""
        if not self._pi_gate_off() and (name or '').strip():
            Product = self.sudo().with_context(active_test=False)
            text = name.strip()
            safe = text.replace('\\', '\\\\').replace('_', '\\_').replace('%', '\\%')
            tokens = [compact(w) for w in text.split() if any(c.isdigit() for c in w)]
            found = Product.search(['|', '|', ('name', '=ilike', safe), ('default_code', '=ilike', safe),
                                    ('pi_part_compact', 'in', [t for t in tokens if len(t) >= 4])], limit=3)
            if found:
                raise ValidationError(self.env._('Produk mirip sudah ada (%s). Pilih produk itu, atau lanjutkan di form lengkap.',
                                                 ', '.join(found.mapped('display_name'))))
        return super().name_create(name)

    def copy(self, default=None):
        return super(ProductTemplate, self.with_context(pi_no_dedupe=True)).copy(default).with_env(self.env)

    @api.onchange('pi_part_number', 'pi_brand', 'pi_model', 'default_code')
    def _onchange_pi_identity(self):
        found = self._pi_duplicates({k: self[k] for k in IDENTITY_FIELDS}, self._origin.ids)
        if found and not self.pi_duplicate_reason:
            return {'warning': {'title': self.env._('Kemungkinan produk ganda'),
                                'message': self.env._('Identitas yang sama sudah dipakai: %s.',
                                                      ', '.join(found[:3].mapped('display_name')))}}

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        default_state = self.default_get(['pi_state']).get('pi_state') or 'active'
        for vals in vals_list:
            if not is_internal(self.env):
                vals.pop('pi_eligibility_status', None)
                if vals.get('pi_blocked'):
                    self._pi_check_block_rights()
            if vals.get('pi_state', default_state) in BLOCKED_STATES:
                vals.update(sale_ok=False, purchase_ok=False)
            elif not is_internal(self.env):
                self._pi_check_create_rights()
        if not self._pi_gate_off():
            for vals in vals_list:
                if not (vals.get('pi_duplicate_reason') or '').strip():
                    self._pi_block_duplicate(vals)
        return super().create(vals_list)

    def _pi_check_create_rights(self):
        """Produk jalur biasa langsung aktif, jadi hanya pemegang izin khusus yang boleh membuatnya.
        Kandidat (menu Kandidat Produk) tidak dibatasi di sini. Proses sistem (sudo) tidak terkena."""
        if self.env.su or self.env.user.has_group(CREATE_GROUP):
            return
        group = self.env.ref(CREATE_GROUP)
        holders = self.env['res.users'].sudo().search(
            [('all_group_ids', 'in', group.id), ('share', '=', False), ('id', '>', 2)], limit=5)
        names = ', '.join(holders.mapped('name')) or self.env._('(belum ada yang ditunjuk; hubungi administrator sistem)')
        if self.has_access('create'):
            raise guide_error(self.env, self.env._(
                'Anda belum diizinkan membuat produk lewat jalur biasa. Usulkan produk baru di Produk Intelijen ▸ Produk ▸ Kandidat Produk, '
                'atau minta orang yang berwenang: %(names)s. Izin ini diatur pada grup "PI — Boleh Membuat Produk Jalur Biasa".',
                names=names),
                              'clickerp_pi_core.action_pi_candidates', self.env._('Buka Kandidat Produk'), operation='read', kind=AccessError)
        raise AccessError(self.env._(
            'Anda belum diizinkan membuat produk. Minta Staf Pembelian mengusulkannya sebagai kandidat, atau minta orang yang berwenang: %(names)s. '
            'Izin ini diatur pada grup "PI — Boleh Membuat Produk Jalur Biasa".', names=names))

    def write(self, vals):
        if not is_internal(self.env):
            if 'pi_state' in vals and any(r.pi_state != vals['pi_state'] for r in self):
                raise UserError(self.env._('Status Master diubah lewat tombol di halaman produk (mis. "Ajukan Tinjauan").'))
            if {'pi_eligibility_status', 'pi_eligibility_checked_at', 'pi_spec_revision'} & set(vals):
                raise AccessError(self.env._('Kolom ini dihitung sistem.'))
            if {'pi_blocked', 'pi_block_reason'} & set(vals):
                self._pi_check_block_rights()
            if (vals.get('sale_ok') or vals.get('purchase_ok')) and any(r.pi_state in BLOCKED_STATES for r in self):
                raise UserError(self.env._('Kandidat belum boleh dijual atau dibeli. Selesaikan tinjauan teknis dulu.'))
        if IDENTITY_FIELDS & set(vals) and not self._pi_gate_off():
            for rec in self:
                changed = {k for k in IDENTITY_FIELDS & set(vals) if compact(rec[k]) != compact(vals[k])}
                if changed and not (vals.get('pi_duplicate_reason', rec.pi_duplicate_reason) or '').strip():
                    identity = {k: vals.get(k, rec[k]) for k in IDENTITY_FIELDS}
                    if 'default_code' not in changed:
                        identity.pop('default_code')
                    self._pi_block_duplicate(identity, rec.ids)
        changed_block = self.filtered(lambda r: 'pi_blocked' in vals and r.pi_blocked != bool(vals['pi_blocked']))
        bump = self.filtered(lambda r: SPEC_FIELDS & set(vals) and any(
            (r[f].id if r._fields[f].type == 'many2one' else r[f] or False) != (vals[f] or False) for f in SPEC_FIELDS & set(vals)))
        if is_internal(self.env) and self.env.context.get('pi_skip_revision'):    # melengkapi yang kosong saat produk digabung
            bump = self.browse()
        res = super().write(vals)
        for rec in bump:
            super(ProductTemplate, rec).write({'pi_spec_revision': rec.pi_spec_revision + 1})
        for rec in changed_block:
            self.env['pi.decision']._log('product_block', rec, 'blocked' if rec.pi_blocked else 'unblocked',
                                         self.env._('%(p)s %(a)s', p=rec.name, a='diblokir' if rec.pi_blocked else 'dibuka blokirnya'),
                                         reason=rec.pi_block_reason)
        if changed_block:
            changed_block._pi_refresh_eligibility()
        return res

    @api.constrains('pi_blocked', 'pi_block_reason')
    def _check_block_reason(self):
        for rec in self:
            if rec.pi_blocked and not (rec.pi_block_reason or '').strip():
                raise ValidationError(self.env._('Tulis alasan blokir supaya tim lain tahu mengapa produk dihentikan.'))

    def _pi_check_block_rights(self):
        if not self.env.su and not (self.env.user.has_group(PRODUCT_ADMIN)
                                    or self.env.user.has_group('clickerp_pi_core.group_pi_governance_admin')):
            raise AccessError(self.env._('Hanya Admin Produk atau Admin Tata Kelola yang dapat memblokir produk.'))

    # ------------------------------------------------------------------ kelayakan
    def _pi_refresh_eligibility(self):
        """Perbarui cache tampilan. Tidak dipakai untuk penegakan."""
        products = self.sudo().exists()
        if not products:
            return
        results = self.env['pi.commercial.service'].sudo()._evaluate(products, context_label='manual')
        for rec in products:
            status = results[rec.id]['status']
            previous = rec.pi_eligibility_status
            internal(rec).write({'pi_eligibility_status': status, 'pi_eligibility_checked_at': self.env.cr.now()})
            if previous and previous != status:
                self.env['clickerp.domain.event']._emit(
                    'pi.eligibility.changed', rec, {'from': previous, 'to': status},
                    key=f'pi.eligibility.changed:{rec.id}:{previous}:{status}:{self.env.cr.now().isoformat()}')

    def action_pi_check_eligibility(self):
        self.ensure_one()
        self._pi_refresh_eligibility()
        result = self.env['pi.commercial.service'].check_offer_eligibility(self, context='manual')[self.id]
        message = '\n'.join(f"{r['code']}: {r['message']}" for r in result['reasons']) or self.env._('Semua persyaratan terpenuhi.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': dict(ELIGIBILITY)[result['status']], 'message': message, 'sticky': result['status'] != 'eligible',
            'type': {'eligible': 'success', 'conditional': 'warning'}.get(result['status'], 'danger'),
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def action_pi_open_offers(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Penawaran Komersial'), 'res_model': 'pi.offer',
                'view_mode': 'list,form', 'domain': [('product_tmpl_id', '=', self.id)],
                'context': {'default_product_tmpl_id': self.id}}

    def action_pi_request_revalidation(self):
        self.ensure_one()
        self.env['pi.commercial.service'].request_revalidation(self, self.env._('Diminta dari halaman produk'))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': self.env._('Permintaan revalidasi dicatat'), 'type': 'success',
            'message': self.env._('Tugas dibuat di proyek Revalidasi Komersial.')}}

    def action_pi_request_verification(self):
        """Buat verifikasi teknis (menunggu keputusan Verifikator Teknis)."""
        self.ensure_one()
        pending = self.env['pi.verification'].search([('product_tmpl_id', '=', self.id), ('kind', '=', 'technical'), ('result', '=', 'pending')], limit=1)
        verification = pending or self.env['pi.verification'].create({'product_tmpl_id': self.id})
        return {'type': 'ir.actions.act_window', 'res_model': 'pi.verification', 'res_id': verification.id, 'view_mode': 'form'}

    # ------------------------------------------------------------------ siklus hidup
    def _pi_transition(self, target, allowed_from, group, extra=None):
        if not self.env.user.has_group(group):
            raise AccessError(self.env._('Peran Anda tidak boleh melakukan perubahan status ini.'))
        self.check_access('read')  # hak ubah diberikan oleh peran di atas; penulisan dilakukan sistem
        labels = dict(PI_STATES)
        for rec in self:
            if rec.pi_state not in allowed_from:
                raise UserError(self.env._('Produk %(p)s berstatus %(s)s; tindakan ini tidak berlaku.', p=rec.name, s=labels[rec.pi_state]))
            previous = rec.pi_state
            internal(rec.sudo()).write({'pi_state': target, **(extra or {})})
            self.env['pi.decision']._log('product_state', rec, target,
                                         self.env._('%(p)s: %(a)s → %(b)s', p=rec.name, a=labels[previous], b=labels[target]))
            self.env['clickerp.domain.event']._emit(
                'pi.product.state.changed', rec, {'from': previous, 'to': target},
                key=f'pi.product.state.changed:{rec.id}:{target}:{self.env.cr.now().isoformat()}')
        self._pi_refresh_eligibility()
        return True

    def action_pi_submit_review(self):
        if not (self.env.user.has_group(PRODUCT_ADMIN) or self.env.user.has_group('clickerp_pi_core.group_pi_purchasing')):
            raise AccessError(self.env._('Hanya Purchasing atau Admin Produk yang dapat mengajukan tinjauan.'))
        group = PRODUCT_ADMIN if self.env.user.has_group(PRODUCT_ADMIN) else 'clickerp_pi_core.group_pi_purchasing'
        return self._pi_transition('under_review', ('candidate',), group)

    def action_pi_approve(self):
        for rec in self:
            latest = self.env['pi.verification'].sudo().search([('product_tmpl_id', '=', rec.id), ('kind', '=', 'technical'), ('result', '!=', 'pending')],
                                                               order='verified_at desc, id desc', limit=1)
            if not latest or not latest._is_valid_at(self.env.cr.now()):
                raise UserError(self.env._('%s belum lulus verifikasi teknis. Klik "Verifikasi Teknis" dan minta Verifikator Teknis memutuskan.',
                                           rec.name))
        return self._pi_transition('approved', ('under_review',), PRODUCT_ADMIN, {'sale_ok': True, 'purchase_ok': True})

    def action_pi_activate(self):
        return self._pi_transition('active', ('approved', 'discontinued'), PRODUCT_ADMIN, {'sale_ok': True, 'purchase_ok': True})

    def action_pi_discontinue(self):
        return self._pi_transition('discontinued', ('approved', 'active'), PRODUCT_ADMIN, {'sale_ok': False, 'purchase_ok': False})

    def action_pi_archive(self):
        return self._pi_transition('archived', ('candidate', 'under_review', 'discontinued'), PRODUCT_ADMIN,
                                   {'sale_ok': False, 'purchase_ok': False, 'active': False})
