"""Penawaran komersial dan versinya. Versi yang sudah diajukan terkunci; koreksi = versi baru."""
import hashlib
import json

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error

from .validity import RENEWABLE
from .util import internal, is_internal, local_end_of_day_inclusive, local_start_of_day, pi_timezone, sealed

COST = 'clickerp_pi_core.group_pi_cost'
PRICING = 'clickerp_pi_core.group_pi_pricing_approver'
APPROVAL_CATEGORY = 'clickerp_pi_core.pi_category_selling_price'
OFFER_KINDS = [('goods', 'Barang'), ('service', 'Jasa'), ('subscription', 'Langganan')]
VERSION_STATES = [('draft', 'Draf'), ('in_review', 'Ditinjau'), ('approved', 'Disetujui'), ('active', 'Aktif'),
                  ('superseded', 'Digantikan'), ('expired', 'Berakhir'), ('withdrawn', 'Ditarik')]
SYSTEM_FIELDS = {'state', 'approval_request_id', 'approved_by', 'approved_at', 'submitter_id', 'snapshot_hash', 'legacy',
                 'legacy_deadline', 'version_no'}
HASH_FIELDS = ('offer_kind', 'supplier_id', 'purchase_cost', 'cost_currency_id', 'fx_rate', 'selling_price', 'currency_id',
               'warranty_months', 'warranty_terms', 'lead_time_days', 'availability_mode', 'special_terms',
               'recurring_price', 'recurring_interval', 'recurring_unit')


class Offer(models.Model):
    _name = 'pi.offer'
    _description = 'Penawaran Komersial'
    _order = 'id desc'

    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, ondelete='restrict', index=True)
    scope = fields.Char('Lingkup', default='default', required=True,
                        help='Kanal/segmen penawaran. Biarkan "default" bila hanya ada satu jenis penawaran untuk produk ini.')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    version_ids = fields.One2many('pi.offer.version', 'offer_id', 'Versi')
    active_version_id = fields.Many2one('pi.offer.version', 'Versi Aktif', readonly=True, copy=False)
    status = fields.Selection([('no_offer', 'Belum Ada Versi Berlaku'), ('active', 'Berlaku'), ('expiring', 'Segera Berakhir'),
                               ('expired', 'Berakhir')], 'Status', compute='_compute_status')

    _unique_scope = models.Constraint('unique(product_tmpl_id, company_id, scope)', 'Produk ini sudah punya penawaran untuk lingkup tersebut.')

    def write(self, vals):
        if not is_internal(self.env):
            if 'active_version_id' in vals:
                raise AccessError(self.env._('Versi aktif ditetapkan otomatis oleh sistem.'))
            if {'product_tmpl_id', 'scope', 'company_id'} & set(vals) and self.sudo().version_ids.filtered(lambda v: v.state != 'draft'):
                raise UserError(self.env._('Penawaran yang versinya sudah diajukan tidak dapat dipindahkan ke produk lain.'))
        return super().write(vals)

    @api.depends('product_tmpl_id', 'scope')
    def _compute_display_name(self):
        for rec in self:
            suffix = '' if rec.scope == 'default' else f' [{rec.scope}]'
            rec.display_name = f'{rec.product_tmpl_id.name or ""}{suffix}'

    @api.depends('version_ids.state', 'version_ids.validity_ids.valid_until', 'version_ids.validity_ids.revoked_at')
    def _compute_status(self):
        now = self.env.cr.now()
        for rec in self:
            version = rec._effective_version(now)
            if not version:
                rec.status = 'no_offer'
                continue
            if version.legacy:
                rec.status = 'active' if version.legacy_deadline and now < version.legacy_deadline else 'expired'
                continue
            validities = version.sudo().validity_ids.filtered(lambda v: v.is_current and v.kind in ('selling_price', 'product_offer'))
            states = {v._status_at(now) for v in validities}
            if not states or states & {'expired', 'revoked'}:
                rec.status = 'expired'
            elif 'expiring' in states:
                rec.status = 'expiring'
            else:
                rec.status = 'active'

    def _effective_version(self, at):
        """Versi yang menentukan kelayakan pada waktu `at` — dihitung, tidak bergantung cron."""
        self.ensure_one()
        candidates = self.sudo().version_ids.filtered(lambda v: v.state in ('active', 'approved', 'expired')).sorted(
            'version_no', reverse=True)
        for version in candidates:
            if version.state != 'approved' or version.legacy:
                return version
            starts = version.validity_ids.filtered(lambda v: v.is_current and v.kind in ('selling_price', 'product_offer'))
            if starts and all(v.valid_from <= at for v in starts):
                return version
        return self.env['pi.offer.version']


class OfferVersion(models.Model):
    _name = 'pi.offer.version'
    _description = 'Versi Penawaran'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'offer_id, version_no desc'

    offer_id = fields.Many2one('pi.offer', 'Penawaran', required=True, ondelete='restrict', index=True)
    product_tmpl_id = fields.Many2one(related='offer_id.product_tmpl_id', string='Produk', store=True)
    company_id = fields.Many2one(related='offer_id.company_id', store=True)
    version_no = fields.Integer('Versi Ke', readonly=True, copy=False)
    state = fields.Selection(VERSION_STATES, 'Status', default='draft', required=True, readonly=True, copy=False, tracking=True,
                             index=True)
    offer_kind = fields.Selection(OFFER_KINDS, 'Jenis Penawaran', required=True, default='goods',
                                  help='Jasa dan langganan tidak memerlukan konfirmasi stok.')
    selling_price = fields.Monetary('Harga Jual', currency_field='currency_id', required=True, tracking=True)
    currency_id = fields.Many2one('res.currency', 'Mata Uang', required=True, default=lambda s: s.env.company.currency_id)
    tier_ids = fields.One2many('pi.offer.version.tier', 'version_id', 'Harga Bertingkat', copy=True)
    supplier_id = fields.Many2one('res.partner', 'Pemasok Sumber Biaya', groups=COST)
    purchase_cost = fields.Monetary('Harga Beli / Unit', currency_field='cost_currency_id', groups=COST)
    cost_currency_id = fields.Many2one('res.currency', 'Mata Uang Biaya', groups=COST,
                                       default=lambda s: s.env.company.currency_id)
    fx_rate = fields.Float('Kurs ke Mata Uang Jual', default=1.0, digits=(16, 6), groups=COST,
                           help='1 unit mata uang biaya = sekian unit mata uang jual. Isi manual sesuai tabel kurs Finance.')
    margin_abs = fields.Monetary('Margin (nilai)', currency_field='currency_id', compute='_compute_margin', store=True, groups=COST)
    margin_pct = fields.Float('Margin %', compute='_compute_margin', store=True, groups=COST,
                              help='(Harga jual − biaya) ÷ harga jual.')
    markup_pct = fields.Float('Markup %', compute='_compute_margin', store=True, groups=COST)
    warranty_months = fields.Integer('Garansi (bulan)', help='Jaminan setelah transaksi. Berbeda dengan masa berlaku penawaran.')
    warranty_terms = fields.Text('Ketentuan Garansi')
    lead_time_days = fields.Integer('Waktu Kirim / Mulai (hari)')
    availability_mode = fields.Selection([('in_stock', 'Ada stok'), ('indent', 'Indent'), ('dropship', 'Dropship'),
                                          ('subject_to_availability', 'Tergantung ketersediaan')], 'Ketersediaan',
                                         default='subject_to_availability')
    special_terms = fields.Text('Ketentuan Khusus')
    recurring_price = fields.Monetary('Harga Berulang', currency_field='currency_id',
                                      help='Hanya untuk langganan; berlaku pada penagihan pertama dan perpanjangan.')
    recurring_interval = fields.Integer('Setiap', default=1)
    recurring_unit = fields.Selection([('month', 'Bulan'), ('year', 'Tahun')], 'Periode', default='month')
    valid_from_date = fields.Date('Berlaku Mulai', help='Kosong = sejak disetujui.')
    valid_until_date = fields.Date('Harga & Penawaran Berlaku Sampai', copy=False,
                                   help='Diisi otomatis menjadi masa berlaku harga jual dan penawaran produk saat diajukan.')
    validity_ids = fields.One2many('pi.validity', 'target_id', 'Masa Berlaku', domain=[('target_model', '=', 'pi.offer.version')])
    approval_request_id = fields.Many2one('clickerp.approval.request', 'Permintaan Persetujuan', readonly=True, copy=False,
                                          ondelete='restrict')
    submitter_id = fields.Many2one('res.users', 'Diajukan Oleh', readonly=True, copy=False)
    approved_by = fields.Many2one('res.users', 'Disetujui Oleh', readonly=True, copy=False)
    approved_at = fields.Datetime('Disetujui Pada', readonly=True, copy=False)
    supersedes_id = fields.Many2one('pi.offer.version', 'Menggantikan', readonly=True, copy=False)
    snapshot_hash = fields.Char('Sidik Isi', readonly=True, copy=False)
    legacy = fields.Boolean('Data Lama Belum Divalidasi', readonly=True, copy=False,
                            help='Penawaran sementara untuk produk yang sudah ada sebelum Product Intelligence dipasang.')
    legacy_deadline = fields.Datetime('Tenggat Validasi Data Lama', readonly=True, copy=False)

    _one_active = models.UniqueIndex('(offer_id) WHERE state = \'active\'', 'Hanya boleh ada satu versi aktif per penawaran.')
    _version_unique = models.Constraint('unique(offer_id, version_no)', 'Nomor versi harus unik.')
    _price_positive = models.Constraint('CHECK(selling_price >= 0)', 'Harga jual tidak boleh negatif.')

    @api.depends('offer_id', 'version_no')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.offer_id.product_tmpl_id.name or ""} — V{rec.version_no}'

    @api.depends('selling_price', 'purchase_cost', 'fx_rate')
    def _compute_margin(self):
        for rec in self.sudo():
            cost = rec.purchase_cost * (rec.fx_rate or 1.0)
            rec.margin_abs = rec.selling_price - cost if cost else 0.0
            rec.margin_pct = (rec.selling_price - cost) / rec.selling_price * 100 if cost and rec.selling_price else 0.0
            rec.markup_pct = (rec.selling_price - cost) / cost * 100 if cost else 0.0

    def _unit_price_for(self, qty):
        self.ensure_one()
        price = self.selling_price
        for tier in self.sudo().tier_ids.sorted('min_qty'):
            if qty >= tier.min_qty:
                price = tier.unit_price
        return price

    # ------------------------------------------------------------------ CRUD & kunci
    @api.model_create_multi
    def create(self, vals_list):
        model = self
        if not is_internal(self.env):
            model, vals_list = sealed(self, vals_list, SYSTEM_FIELDS)
        for vals in vals_list:
            if not vals.get('version_no'):
                offer = self.env['pi.offer'].browse(vals.get('offer_id') or self.env.context.get('default_offer_id'))
                self.env.cr.execute('SELECT id FROM pi_offer WHERE id = %s FOR UPDATE', [offer.id or 0])
                last = self.sudo().search([('offer_id', '=', offer.id)], order='version_no desc', limit=1)
                batch = [v['version_no'] for v in vals_list if v.get('offer_id') == offer.id and v.get('version_no')]
                vals['version_no'] = max([last.version_no if last else 0, *batch]) + 1
        return super(OfferVersion, model.with_context(default_target_model='pi.offer.version')).create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if SYSTEM_FIELDS & set(vals):
                raise AccessError(self.env._('Status dan jejak persetujuan diubah lewat tombol alur, bukan diedit langsung.'))
            locked = self.filtered(lambda r: r.state != 'draft')
            content = set(vals) - {'message_follower_ids', 'activity_ids', 'message_ids', 'message_main_attachment_id'}
            if locked and content:
                raise UserError(self.env._('Versi %s sudah diajukan/disetujui sehingga terkunci. Buat versi baru dengan tombol '
                                           '"Buat Revisi".', locked[0].display_name))
        return super(OfferVersion, self.with_context(default_target_model='pi.offer.version')).write(vals)

    def unlink(self):
        if any(r.state != 'draft' or r.approval_request_id for r in self):
            raise UserError(self.env._('Versi yang pernah diajukan tidak dapat dihapus; riwayatnya harus tetap ada.'))
        self.sudo().validity_ids.unlink()
        return super().unlink()

    def copy_data(self, default=None):
        default = dict(default or {})
        default.setdefault('validity_ids', [])
        return super().copy_data(default)

    # ------------------------------------------------------------------ sidik isi
    def _content(self):
        self.ensure_one()
        rec = self.sudo()
        data = {}
        for name in HASH_FIELDS:
            value = rec[name]
            data[name] = value.id if hasattr(value, 'ids') else value
        data['tiers'] = sorted((t.min_qty, t.unit_price) for t in rec.tier_ids)
        data['validity'] = sorted((v.kind, str(v.valid_from), str(v.valid_until)) for v in rec.validity_ids
                                  if v.is_current and v.kind not in RENEWABLE)
        return data

    def _hash(self):
        return hashlib.sha256(json.dumps(self._content(), sort_keys=True, default=str).encode()).hexdigest()

    def _verify_hash(self):
        self.ensure_one()
        return not self.snapshot_hash or self.snapshot_hash == self._hash()

    # ------------------------------------------------------------------ alur
    def _sync_quick_validities(self):
        Validity = self.env['pi.validity']
        tz = pi_timezone(self.env, self.company_id)
        for kind in ('selling_price', 'product_offer'):
            current = self.sudo().validity_ids.filtered(lambda v: v.kind == kind and v.is_current)
            if not self.valid_until_date:
                continue
            vals = {'valid_from': local_start_of_day(self.valid_from_date, tz) if self.valid_from_date else self.env.cr.now(),
                    'valid_until': local_end_of_day_inclusive(self.valid_until_date, tz), 'end_mode': 'end_of_day_inclusive'}
            if current:
                current.write(vals)
            else:
                Validity.sudo().create({'kind': kind, 'target_model': self._name, 'target_id': self.id,
                                        'company_id': self.company_id.id, 'source': self.display_name,
                                        'responsible_id': self.env.uid, **vals})
        self.invalidate_recordset(['validity_ids'])

    def action_submit(self):
        """Ajukan persetujuan harga. Matriks belum diisi → semua Penyetuju Harga selain pemohon (satu persetujuan)."""
        self.check_access('write')
        for rec in self:
            if rec.state != 'draft':
                raise UserError(self.env._('Hanya versi berstatus Draf yang dapat diajukan.'))
            if rec.selling_price <= 0:
                raise UserError(self.env._('Isi "Harga Jual" lebih dulu, lalu ajukan.'))
            if rec.offer_kind == 'subscription' and rec.recurring_price <= 0:
                raise UserError(self.env._('Penawaran langganan memerlukan "Harga Berulang".'))
            rec._sync_quick_validities()
            now = self.env.cr.now()
            current = rec.sudo().validity_ids.filtered('is_current')
            for kind, label in (('selling_price', 'Harga Jual'), ('product_offer', 'Penawaran Produk')):
                validity = current.filtered(lambda v: v.kind == kind)
                if not validity:
                    raise UserError(self.env._('Isi "Harga & Penawaran Berlaku Sampai" (atau tambahkan masa berlaku %s).', label))
                if validity.valid_until <= now:
                    raise UserError(self.env._('Masa berlaku %s sudah lewat. Pilih tanggal yang akan datang.', label))
            approvers = self.env.ref(PRICING).sudo().all_user_ids.filtered(
                lambda u: u.active and not u.share and u.id != self.env.uid and rec.company_id in u.company_ids)
            if not approvers:
                raise guide_error(self.env, self.env._('Belum ada Penyetuju Harga selain Anda. Tambahkan pengguna '
                                           'ke peran "PI — Penyetuju Harga" di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.'),
                                  'base.action_res_users', self.env._('Buka Pengguna & Peran'), record=rec)
            category = self.env.ref(APPROVAL_CATEGORY)
            request = self.env['clickerp.approval.request'].sudo().create({
                'category_id': category.id, 'name': self.env._('Harga jual: %s', rec.display_name),
                'request_owner_id': self.env.uid, 'res_model': self._name, 'res_id': rec.id, 'amount': rec.selling_price,
                'reference': rec.display_name, 'company_id': rec.company_id.id,
                'approver_ids': [(0, 0, {'user_id': u.id}) for u in approvers],
            })
            request.action_confirm()
            internal(rec).write({'state': 'in_review', 'approval_request_id': request.id, 'submitter_id': self.env.uid})
            self.env['clickerp.domain.event']._emit('pi.offer.version.submitted', rec, {'request_id': request.id},
                                                    key=f'pi.offer.version.submitted:{rec.id}:{request.id}')
        return True

    def _clickerp_on_approval(self, request, state):
        """Dipanggil mesin persetujuan. Keputusan hanya sah bila diambil Penyetuju Harga yang bukan pemohon."""
        rec = self.sudo()
        if rec.state != 'in_review' or rec.approval_request_id != request.sudo():
            return
        actor = self.env.user
        approved_users = request.sudo().approver_ids.filtered(lambda a: a.status == 'approved').user_id
        if state == 'approved':
            if request.forced or not actor.has_group(PRICING) or actor == rec.submitter_id or actor not in approved_users:
                raise UserError(self.env._('Harga jual hanya dapat disetujui oleh Penyetuju Harga yang bukan pemohon. '
                                           'Persetujuan paksa tidak berlaku untuk versi penawaran.'))
            internal(rec).write({'state': 'approved', 'approved_by': actor.id, 'approved_at': self.env.cr.now()})
            internal(rec).write({'snapshot_hash': rec._hash()})
            self.env['pi.decision']._log(
                'offer_approval', rec, 'approved', self.env._('%s disetujui', rec.display_name), approval=request, user=actor,
                evidence={'selling_price': rec.selling_price, 'currency': rec.currency_id.name, 'margin_pct': rec.margin_pct,
                          'validity': [(v.kind, v.valid_from, v.valid_until) for v in rec.validity_ids if v.is_current]})
            self.env['clickerp.domain.event']._emit('pi.offer.version.approved', rec, {}, key=f'pi.offer.version.approved:{rec.id}')
            if rec._has_started(self.env.cr.now()):
                rec._activate()
        else:
            internal(rec).write({'state': 'draft', 'approval_request_id': False})
            self.env['pi.decision']._log('offer_approval', rec, 'refused', self.env._('%s ditolak', rec.display_name),
                                         approval=request, user=actor)
            rec.message_post(body=self.env._('Persetujuan ditolak oleh %s. Perbaiki lalu ajukan lagi.', actor.name))

    def _has_started(self, at):
        self.ensure_one()
        validities = self.sudo().validity_ids.filtered(lambda v: v.is_current and v.kind in ('selling_price', 'product_offer'))
        return bool(validities) and all(v.valid_from <= at for v in validities)

    def _activate(self):
        """Atomik: kunci penawaran, gantikan versi aktif lama, aktifkan versi ini."""
        for rec in self.sudo():
            rec.flush_recordset()
            self.env.cr.execute('SELECT id FROM pi_offer WHERE id = %s FOR UPDATE', [rec.offer_id.id])
            old = rec.offer_id.version_ids.filtered(lambda v: v.state in ('active', 'expired', 'approved') and v.id != rec.id
                                                    and v.version_no < rec.version_no)
            if old:
                internal(old).write({'state': 'superseded'})
                old.flush_recordset(['state'])
                for version in old:
                    self.env['clickerp.domain.event']._emit('pi.offer.version.superseded', version, {'by': rec.id},
                                                            key=f'pi.offer.version.superseded:{version.id}')
            internal(rec).write({'state': 'active'})
            internal(rec.offer_id).write({'active_version_id': rec.id})
            self.env['pi.decision']._log('offer_activation', rec, 'active', self.env._('%s menjadi versi aktif', rec.display_name))
            self.env['clickerp.domain.event']._emit('pi.offer.version.activated', rec, {'product_tmpl_id': rec.product_tmpl_id.id},
                                                    key=f'pi.offer.version.activated:{rec.id}')
        self.sudo().product_tmpl_id._pi_refresh_eligibility()

    def action_activate(self):
        """Aktifkan versi disetujui yang jadwal mulainya sudah tiba (biasanya otomatis)."""
        if not self.env.user.has_group(PRICING):
            raise AccessError(self.env._('Hanya Penyetuju Harga yang dapat mengaktifkan versi.'))
        for rec in self:
            if rec.state != 'approved':
                raise UserError(self.env._('Hanya versi berstatus Disetujui yang dapat diaktifkan.'))
            if not rec._has_started(self.env.cr.now()):
                raise UserError(self.env._('Versi ini belum mulai berlaku. Sistem mengaktifkannya otomatis pada tanggal mulai.'))
            newer = rec.offer_id.sudo().version_ids.filtered(lambda v: v.version_no > rec.version_no and v.state == 'active')
            if newer:
                raise UserError(self.env._('Sudah ada versi yang lebih baru dan aktif (%s).', newer[0].display_name))
            rec._activate()
        return True

    def action_withdraw(self):
        if not self.env.user.has_group(PRICING):
            raise AccessError(self.env._('Hanya Penyetuju Harga yang dapat menarik versi.'))
        for rec in self:
            if rec.state not in ('approved', 'active'):
                raise UserError(self.env._('Hanya versi Disetujui atau Aktif yang dapat ditarik.'))
            internal(rec.sudo()).write({'state': 'withdrawn'})
            if rec.offer_id.active_version_id == rec:
                internal(rec.offer_id.sudo()).write({'active_version_id': False})
            self.env['pi.decision']._log('offer_activation', rec, 'withdrawn', self.env._('%s ditarik', rec.display_name))
            self.env['clickerp.domain.event']._emit('pi.offer.version.withdrawn', rec, {}, key=f'pi.offer.version.withdrawn:{rec.id}')
        self.sudo().product_tmpl_id._pi_refresh_eligibility()
        return True

    def action_new_revision(self):
        self.ensure_one()
        self.check_access('create')
        draft = self.sudo().offer_id.version_ids.filtered(lambda v: v.state == 'draft')[:1]
        if not draft:
            draft = self.copy()
            internal(draft.sudo()).write({'supersedes_id': self.id})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': draft.id, 'view_mode': 'form'}

    def action_request_revalidation(self):
        self.ensure_one()
        self.env['pi.commercial.service'].request_revalidation(self, self.env._('Diminta dari versi penawaran'))
        return True

    def action_open_approval(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'clickerp.approval.request', 'res_id': self.approval_request_id.id,
                'view_mode': 'form'}

    @api.model
    def _sync_lifecycle(self, now):
        """Cache status: aktifkan versi terjadwal yang sudah mulai; tandai versi aktif yang habis. Dipanggil cron."""
        for version in self.sudo().search([('state', '=', 'approved')]):
            if version._has_started(now) and not version.offer_id.version_ids.filtered(
                    lambda v: v.version_no > version.version_no and v.state == 'active'):
                version._activate()
        for version in self.sudo().search([('state', '=', 'active')]):
            if version.legacy:
                expired = version.legacy_deadline and now >= version.legacy_deadline
            else:
                validities = version.validity_ids.filtered(lambda v: v.is_current and v.kind in ('selling_price', 'product_offer'))
                expired = any(v._status_at(now) in ('expired', 'revoked') for v in validities)
            if expired:
                internal(version).write({'state': 'expired'})
                self.env['clickerp.domain.event']._emit('pi.offer.version.expired', version, {},
                                                        key=f'pi.offer.version.expired:{version.id}')
                version.product_tmpl_id._pi_refresh_eligibility()


class OfferVersionTier(models.Model):
    _name = 'pi.offer.version.tier'
    _description = 'Harga Bertingkat Versi Penawaran'
    _order = 'min_qty'

    version_id = fields.Many2one('pi.offer.version', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='version_id.company_id', store=True)
    min_qty = fields.Float('Jumlah Minimal', required=True)
    unit_price = fields.Monetary('Harga / Unit', currency_field='currency_id', required=True)
    currency_id = fields.Many2one(related='version_id.currency_id')

    def _check_draft(self, versions):
        if not is_internal(self.env) and versions.filtered(lambda v: v.state != 'draft'):
            raise UserError(self.env._('Harga bertingkat versi yang sudah diajukan terkunci. Buat versi baru.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_draft(self.env['pi.offer.version'].browse([v.get('version_id') for v in vals_list if v.get('version_id')]))
        return super().create(vals_list)

    def write(self, vals):
        self._check_draft(self.version_id)
        return super().write(vals)

    def unlink(self):
        self._check_draft(self.version_id)
        return super().unlink()


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def action_cancel(self):
        """Permintaan dibatalkan → versi penawaran kembali menjadi draf (tidak tertahan di "Ditinjau")."""
        res = super().action_cancel()
        for request in self.filtered(lambda r: r.res_model == 'pi.offer.version'):
            version = self.env['pi.offer.version'].sudo().browse(request.res_id).exists()
            if version and version.state == 'in_review' and version.approval_request_id == request:
                internal(version).write({'state': 'draft', 'approval_request_id': False})
        return res
