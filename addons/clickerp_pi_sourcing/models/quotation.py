"""Kutipan pemasok: satu produk boleh punya banyak kutipan berbeda masa berlaku. Kutipan yang lolos verifikasi
menulis `product.supplierinfo` (satu arah, PI → Odoo) dan menutupnya saat ditarik atau digantikan."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import format_date

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_pi_core.models.util import (internal, is_internal, local_end_of_day_inclusive, local_start_of_day,
                                                      pi_timezone, utc_to_local)
from odoo.addons.clickerp_pi_core.models.validity import parse_schedule, status_at

PURCHASING = 'clickerp_pi_core.group_pi_purchasing'
STATES = [('received', 'Diterima'), ('verified', 'Terverifikasi'), ('valid', 'Berlaku'), ('expiring', 'Segera Berakhir'),
          ('expired', 'Berakhir'), ('withdrawn', 'Ditarik'), ('superseded', 'Digantikan')]
SYSTEM_FIELDS = {'state', 'verified_by', 'verified_at', 'name'}
EDITABLE_AFTER_VERIFY = {'zf_meta', 'owner_id', 'withdraw_reason', 'notes', 'message_follower_ids', 'activity_ids', 'message_ids', 'message_main_attachment_id', 'attachment_ids'}
LINE_SYSTEM_FIELDS = {'supplierinfo_id', 'ai_checked'}


class SupplierQuotation(models.Model):
    _name = 'pi.supplier.quotation'
    _description = 'Kutipan Pemasok'
    _inherit = ['pi.owner.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = 'received_at desc, id desc'

    name = fields.Char('Nomor', readonly=True, copy=False, default='Baru', index=True)
    supplier_reference = fields.Char('Nomor Kutipan Pemasok', tracking=True,
                                     help='Nomor/ID kutipan di dokumen pemasok. Revisi dari kutipan yang sama memakai nomor yang sama.')
    revision_no = fields.Integer('Revisi Ke', default=1, readonly=True, copy=False)
    partner_id = fields.Many2one('res.partner', 'Pemasok', required=True, index=True, tracking=True, ondelete='restrict')
    supplier_state = fields.Selection([('draft', 'Draf'), ('under_review', 'Ditinjau'), ('approved', 'Disetujui'), ('suspended', 'Ditangguhkan'),
                                       ('rejected', 'Ditolak'), ('none', 'Belum punya profil')], 'Status Pemasok', compute='_compute_supplier_profile')
    supplier_profile_id = fields.Many2one('pi.supplier.profile', 'Profil Pemasok', compute='_compute_supplier_profile')
    received_at = fields.Datetime('Diterima Pada', default=lambda s: s.env.cr.now(), required=True)
    valid_from_date = fields.Date('Berlaku Mulai', default=fields.Date.context_today, required=True)
    valid_until_date = fields.Date('Berlaku Sampai', required=True, tracking=True,
                                   help='Sampai tanggal ini (pukul 23:59 menurut zona waktu perusahaan) harga masih bisa dipegang.')
    valid_from = fields.Datetime('Mulai (UTC)', compute='_compute_valid_dt', store=True, index=True)
    valid_until = fields.Datetime('Berakhir Sebelum (UTC)', compute='_compute_valid_dt', store=True, index=True)
    period_label = fields.Char('Periode', compute='_compute_period_label')
    currency_id = fields.Many2one('res.currency', 'Mata Uang', required=True, default=lambda s: s.env.company.currency_id, tracking=True)
    incoterm_id = fields.Many2one('account.incoterms', 'Incoterm')
    payment_term_id = fields.Many2one('account.payment.term', 'Syarat Bayar')
    state = fields.Selection(STATES, 'Status', default='received', required=True, readonly=True, copy=False, tracking=True, index=True,
                             help='Status disegarkan terhadap waktu setiap kali dibuka dan oleh penjadwal; penegakan selalu menghitung dari waktu.')
    effective_state = fields.Selection(STATES, 'Status Sekarang', compute='_compute_effective_state')
    supersedes_id = fields.Many2one('pi.supplier.quotation', 'Merevisi', readonly=True, copy=False)
    superseded_by_id = fields.Many2one('pi.supplier.quotation', 'Digantikan Oleh', readonly=True, copy=False)
    line_ids = fields.One2many('pi.supplier.quotation.line', 'quotation_id', 'Baris', copy=True)
    owner_id = fields.Many2one('res.users', 'Penanggung Jawab (Purchasing)', default=lambda s: s.env.user, domain=[('share', '=', False)], tracking=True)
    verified_by = fields.Many2one('res.users', 'Diverifikasi Oleh', readonly=True, copy=False)
    verified_at = fields.Datetime('Diverifikasi Pada', readonly=True, copy=False)
    withdraw_reason = fields.Text('Alasan Penarikan', copy=False)
    notes = fields.Text('Catatan Internal')
    ai_pending_count = fields.Integer('Baris AI Belum Diperiksa', compute='_compute_ai_pending')
    warning_text = fields.Text('Peringatan', compute='_compute_warning_text')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)

    _ref_unique = models.UniqueIndex("(partner_id, supplier_reference, revision_no, company_id) WHERE supplier_reference IS NOT NULL",
                                     'Nomor kutipan pemasok ini sudah tercatat. Revisi harus memakai "Buat Revisi".')

    # ------------------------------------------------------------------ hitungan
    @api.depends('partner_id', 'company_id')
    def _compute_supplier_profile(self):
        for rec in self:
            profile = self.env['pi.supplier.profile'].sudo().search([
                ('partner_id', '=', rec.partner_id.id), ('company_id', '=', rec.company_id.id)], limit=1) if rec.partner_id else False
            rec.supplier_profile_id = profile
            rec.supplier_state = profile.state if profile else 'none'

    @api.depends('valid_from_date', 'valid_until_date', 'company_id')
    def _compute_valid_dt(self):
        for rec in self:
            tz = pi_timezone(self.env, rec.company_id)
            rec.valid_from = local_start_of_day(rec.valid_from_date, tz) if rec.valid_from_date else False
            rec.valid_until = local_end_of_day_inclusive(rec.valid_until_date, tz) if rec.valid_until_date else False

    @api.depends('valid_until')
    def _compute_period_label(self):
        for rec in self:
            if not rec.valid_until:
                rec.period_label = False
                continue
            last = utc_to_local(rec.valid_until - timedelta(seconds=1), pi_timezone(self.env, rec.company_id))
            rec.period_label = 'sampai %s 23:59 %s' % (format_date(self.env, last.date(), date_format='d MMM yyyy'), last.tzname())

    def _effective_state_at(self, at):
        """Status otoritatif: fungsi waktu. Kolom `state` hanyalah cache untuk filter."""
        self.ensure_one()
        if self.state in ('received', 'withdrawn', 'superseded'):
            return self.state
        if not (self.valid_from and self.valid_until):
            return self.state
        validity = self._get_validity()
        days = parse_schedule(validity.reminder_schedule if validity else None)
        status = status_at(self.valid_from, self.valid_until, at, days[0] if days else 30)
        return {'scheduled': 'verified', 'valid': 'valid', 'expiring': 'expiring', 'expired': 'expired'}[status]

    def _compute_effective_state(self):
        now = self.env.cr.now()
        for rec in self:
            rec.effective_state = rec._effective_state_at(now)

    def _is_usable(self, at=None):
        self.ensure_one()
        return self._effective_state_at(at or self.env.cr.now()) in ('valid', 'expiring')

    @api.depends('line_ids.ai_suggested', 'line_ids.ai_checked')
    def _compute_ai_pending(self):
        for rec in self:
            rec.ai_pending_count = len(rec.line_ids.filtered(lambda l: l.ai_suggested and not l.ai_checked))

    @api.depends('supplier_state', 'state', 'line_ids.product_tmpl_id', 'ai_pending_count', 'valid_until')
    def _compute_warning_text(self):
        for rec in self:
            notes = []
            if rec.partner_id and rec.supplier_state != 'approved':
                notes.append(self.env._('Pemasok belum berstatus Disetujui (%s). Kutipannya belum layak jadi dasar penawaran.',
                                        dict(rec._fields['supplier_state'].selection)[rec.supplier_state]))
            if rec.ai_pending_count:
                notes.append(self.env._('%s baris hasil ekstraksi AI belum Anda periksa.', rec.ai_pending_count))
            if rec.line_ids.filtered(lambda l: not l.product_tmpl_id):
                notes.append(self.env._('Ada baris tanpa produk; pilih produk (atau kandidat) agar harga bisa dipakai.'))
            rec.warning_text = '\n'.join(notes) or False

    def _get_validity(self):
        self.ensure_one()
        return self.env['pi.validity'].sudo().search([('target_model', '=', self._name), ('target_id', '=', self.id), ('kind', '=', 'supplier_quotation'),
                                                      ('is_current', '=', True)], limit=1)

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not is_internal(self.env):
                for name in SYSTEM_FIELDS:
                    vals.pop(name, None)
            if not vals.get('name') or vals.get('name') == 'Baru':
                vals['name'] = self.env['ir.sequence'].next_by_code('pi.supplier.quotation') or 'Baru'
        records = super().create(vals_list)
        records._sync_validity()
        option_id = self.env.context.get('pi_discovery_option_id')
        if option_id and len(records) == 1:
            option = self.env['pi.discovery.option'].browse(option_id).exists()
            line = records.line_ids.filtered(lambda l: l.product_tmpl_id == option.product_tmpl_id)[:1]
            if option and line and not option.quotation_line_id:
                option.quotation_line_id = line
        return records

    def write(self, vals):
        if not is_internal(self.env):
            if SYSTEM_FIELDS & set(vals):
                raise AccessError(self.env._('Status kutipan diubah lewat tombol alur ("Verifikasi", "Tarik", "Buat Revisi"), bukan diedit langsung.'))
            locked = self.filtered(lambda r: r.state != 'received')
            if locked and set(vals) - EDITABLE_AFTER_VERIFY:
                raise UserError(self.env._('Kutipan %s sudah diverifikasi sehingga terkunci. Gunakan "Buat Revisi" untuk perubahan.',
                                           locked[0].display_name))
        res = super().write(vals)
        if {'valid_from_date', 'valid_until_date', 'owner_id', 'company_id'} & set(vals):
            self._sync_validity()
        return res

    def unlink(self):
        if any(r.state != 'received' for r in self):
            raise UserError(self.env._('Kutipan yang sudah diverifikasi tidak dapat dihapus; riwayat harga harus tetap ada. Gunakan "Tarik".'))
        self.env['pi.validity'].sudo().search([('target_model', '=', self._name), ('target_id', 'in', self.ids)]).unlink()
        return super().unlink()

    @api.constrains('valid_from_date', 'valid_until_date')
    def _check_dates(self):
        for rec in self:
            if rec.valid_from_date and rec.valid_until_date and rec.valid_until_date < rec.valid_from_date:
                raise ValidationError(self.env._('"Berlaku Sampai" harus sama atau setelah "Berlaku Mulai".'))

    def _sync_validity(self):
        """Satu catatan masa berlaku `supplier_quotation` per kutipan (mesin validitas bersama)."""
        Validity = self.env['pi.validity'].sudo()
        for rec in self:
            if not rec.valid_until or rec.state in ('withdrawn', 'superseded'):
                continue
            current = Validity.search([('target_model', '=', rec._name), ('target_id', '=', rec.id), ('kind', '=', 'supplier_quotation'),
                                       ('is_current', '=', True)], limit=1)
            vals = {'valid_from': rec.valid_from, 'valid_until': rec.valid_until, 'end_mode': 'end_of_day_inclusive',
                    'responsible_id': rec.owner_id.id or self.env.uid, 'source': rec.display_name}
            if current:
                current.write(vals)
            else:
                Validity.create({'kind': 'supplier_quotation', 'target_model': rec._name, 'target_id': rec.id,
                                 'company_id': rec.company_id.id, **vals})

    # ------------------------------------------------------------------ verifikasi
    def _require_purchasing(self):
        if not self.env.user.has_group(PURCHASING):
            raise AccessError(self.env._('Hanya peran Purchasing yang dapat memverifikasi atau menarik kutipan.'))
        self.check_access('write')

    def _gate_supplier(self):
        """Gerbang pemasok: bawaan hanya memperingatkan; bila diaktifkan, kutipan dari pemasok belum Disetujui ditolak."""
        gate = self.env['ir.config_parameter'].sudo().get_str('clickerp_pi_sourcing.require_approved_supplier')
        if gate in ('1', 'true', 'True'):
            for rec in self:
                if rec.supplier_state != 'approved':
                    raise guide_error(self.env, self.env._('Pemasok %s belum disetujui. Selesaikan "Persetujuan Pemasok" di profilnya dulu '
                                               '(gerbang pemasok sedang aktif di pengaturan Sourcing).', rec.partner_id.display_name),
                                      'clickerp_pi_sourcing.action_pi_supplier', self.env._('Buka Profil Pemasok'), {'search_default_partner_id': rec.partner_id.id}, operation='read')

    def action_verify(self):
        self._require_purchasing()
        for rec in self:
            if rec.state != 'received':
                raise UserError(self.env._('Hanya kutipan berstatus Diterima yang dapat diverifikasi.'))
            if not rec.line_ids:
                raise UserError(self.env._('Tambahkan minimal satu baris produk dan harga, lalu klik "Verifikasi".'))
            if rec.valid_until <= self.env.cr.now():
                raise UserError(self.env._('Kutipan ini sudah lewat masa berlakunya (%s). Minta kutipan baru ke pemasok.', rec.period_label))
            bad = rec.line_ids.filtered(lambda l: l.unit_price <= 0)
            if bad:
                raise UserError(self.env._('Isi harga lebih dari nol pada semua baris (baris: %s).', ', '.join(bad.mapped('display_name'))))
            if rec.line_ids.filtered(lambda l: not l.product_tmpl_id):
                raise UserError(self.env._('Pilih produk (atau kandidat) pada semua baris sebelum verifikasi.'))
            if rec.ai_pending_count:
                raise UserError(self.env._('%s baris hasil ekstraksi AI belum diperiksa. Buka baris, cocokkan dengan dokumen pemasok, '
                                           'lalu centang "Sudah Saya Periksa".', rec.ai_pending_count))
            rec._gate_supplier()
            internal(rec).write({'state': 'verified', 'verified_by': self.env.uid, 'verified_at': self.env.cr.now()})
            rec._sync_validity()
            self.env['pi.decision']._log('quotation', rec, 'verified', self.env._('Kutipan %s diverifikasi', rec.display_name))
            self.env['clickerp.domain.event']._emit('pi.supplier.quotation.received', rec, {'partner_id': rec.partner_id.id},
                                                    key=f'pi.supplier.quotation.received:{rec.id}')
            self.env['clickerp.domain.event']._emit('pi.supplier.quotation.verified', rec, {'partner_id': rec.partner_id.id},
                                                    key=f'pi.supplier.quotation.verified:{rec.id}')
            rec.line_ids._sync_supplierinfo()
            if rec.supersedes_id:
                rec.supersedes_id._supersede(rec)
            rec._sync_state()
        return True

    def _supersede(self, new):
        """Kutipan baru terverifikasi menggantikan kutipan ini; dampak harga dihitung terhadap baris yang sama."""
        self.ensure_one()
        if self.state in ('withdrawn', 'superseded'):
            return
        changed = self._price_changes(new)
        internal(self).write({'state': 'superseded', 'superseded_by_id': new.id})
        self.line_ids._close_supplierinfo()
        self._revoke_validity(self.env._('Digantikan oleh %s', new.display_name))
        self.env['pi.decision']._log('quotation', self, 'superseded', self.env._('Kutipan %s digantikan %s', self.display_name, new.display_name))
        self.env['clickerp.domain.event']._emit('pi.supplier.quotation.superseded', self, {'by': new.id},
                                                key=f'pi.supplier.quotation.superseded:{self.id}')
        if changed:
            self._emit_cost_changed(changed, self.env._('Harga kutipan berubah pada %s', new.display_name))
            self.env['clickerp.domain.event']._emit('pi.purchase.price.changed', self, {'by': new.id}, key=f'pi.purchase.price.changed:{self.id}')

    def _price_changes(self, new):
        """Baris lama yang harganya berubah (atau tidak ada lagi) pada kutipan baru, kunci: (produk, jumlah minimal)."""
        self.ensure_one()
        fresh = {(l.product_tmpl_id.id, l.min_qty): l for l in new.line_ids}
        changed = self.env['pi.supplier.quotation.line']
        for line in self.line_ids:
            other = fresh.get((line.product_tmpl_id.id, line.min_qty))
            if not other or other.unit_price != line.unit_price or other.currency_id != line.currency_id:
                changed |= line
        return changed

    def _emit_cost_changed(self, lines, reason):
        Analysis = self.env['pi.cost.analysis'].sudo()
        for analysis in Analysis.search([('quotation_line_id', 'in', lines.ids), ('state', '!=', 'superseded')]):
            self.env['clickerp.domain.event']._emit(
                'pi.cost.changed', analysis, {'reason': reason, 'quotation_id': self.id},
                key=f'pi.cost.changed:{analysis.id}:{self.id}:{self.state}')

    def _revoke_validity(self, reason):
        for validity in self.env['pi.validity'].sudo().search([('target_model', '=', self._name), ('target_id', 'in', self.ids),
                                                               ('kind', '=', 'supplier_quotation'), ('is_current', '=', True),
                                                               ('revoked_at', '=', False)]):
            internal(validity).write({'revoked_at': self.env.cr.now(), 'revoke_reason': (reason or '')[:200]})
            validity._sync_status()

    def action_withdraw(self):
        self._require_purchasing()
        for rec in self:
            if rec.state not in ('verified', 'valid', 'expiring', 'expired'):
                raise UserError(self.env._('Hanya kutipan terverifikasi yang dapat ditarik.'))
            reason = (rec.withdraw_reason or '').strip()
            if not reason:
                raise UserError(self.env._('Isi "Alasan Penarikan" (mis. pemasok membatalkan harga), lalu klik "Tarik".'))
            lines = rec.line_ids
            internal(rec).write({'state': 'withdrawn'})
            lines._close_supplierinfo()
            rec._revoke_validity(reason)
            rec._propagate_withdrawal(reason)
            self.env['pi.decision']._log('quotation', rec, 'withdrawn', self.env._('Kutipan %s ditarik', rec.display_name), reason=reason)
            self.env['clickerp.domain.event']._emit('pi.supplier.quotation.withdrawn', rec, {}, key=f'pi.supplier.quotation.withdrawn:{rec.id}')
            rec._emit_cost_changed(lines, reason)
        return True

    def _propagate_withdrawal(self, reason):
        """Versi penawaran yang memakai kutipan ini kehilangan dasar biaya: masa berlaku kutipan pada versi dicabut (R07)
        dan revalidasi diminta."""
        versions = self.env['pi.offer.version'].sudo().search([
            ('quotation_line_id.quotation_id', 'in', self.ids), ('state', 'in', ('in_review', 'approved', 'active'))])
        for version in versions:
            for validity in version.validity_ids.filtered(lambda v: v.kind == 'supplier_quotation' and v.is_current and not v.revoked_at):
                internal(validity).write({'revoked_at': self.env.cr.now(), 'revoke_reason': (reason or '')[:200]})
                validity._sync_status()
            self.env['pi.commercial.service'].sudo().request_revalidation(
                version, self.env._('Kutipan pemasok %s ditarik: %s', self.display_name, reason), code=f'pi.quotation:{self.id}', priority='1')
        versions.product_tmpl_id._pi_refresh_eligibility()

    def action_revise(self):
        """Revisi = rekaman baru (kutipan lama tetap utuh). Kutipan lama baru digantikan setelah revisi diverifikasi."""
        self._require_purchasing()
        self.ensure_one()
        if self.state in ('received', 'withdrawn', 'superseded'):
            raise UserError(self.env._('Revisi dibuat dari kutipan yang sudah diverifikasi dan masih berjalan.'))
        existing = self.search([('supersedes_id', '=', self.id), ('state', '=', 'received')], limit=1)
        if existing:
            new = existing
        else:
            new = self.copy({'received_at': self.env.cr.now(), 'revision_no': self.revision_no + 1, 'state': 'received'})
            internal(new).write({'supersedes_id': self.id})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': new.id, 'view_mode': 'form'}

    def action_extract_ai(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ekstrak Kutipan dengan AI'), 'res_model': 'pi.quotation.extract',
                'view_mode': 'form', 'target': 'new', 'context': {'default_quotation_id': self.id}}

    def action_open_cost_analyses(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Analisis Biaya'), 'res_model': 'pi.cost.analysis', 'view_mode': 'list,form',
                'domain': [('quotation_line_id.quotation_id', '=', self.id)]}

    # ------------------------------------------------------------------ cache status (cron)
    def _sync_state(self, at=None):
        """Selaraskan cache `state` dengan waktu; terbitkan peristiwa `expiring/expired` dan tutup baris harga yang habis."""
        at = at or self.env.cr.now()
        for rec in self.sudo():
            effective = rec._effective_state_at(at)
            if effective != rec.state and rec.state in ('verified', 'valid', 'expiring'):
                internal(rec).write({'state': effective})
                if effective == 'expired':
                    self.env['clickerp.domain.event']._emit('pi.supplier.quotation.expired', rec, {},
                                                            key=f'pi.supplier.quotation.expired:{rec.id}')
                elif effective == 'expiring':
                    self.env['clickerp.domain.event']._emit('pi.supplier.quotation.expiring', rec, {},
                                                            key=f'pi.supplier.quotation.expiring:{rec.id}')

    @api.model
    def _cron_sync_states(self):
        self.sudo().search([('state', 'in', ('verified', 'valid', 'expiring'))])._sync_state()


class SupplierQuotationLine(models.Model):
    _name = 'pi.supplier.quotation.line'
    _description = 'Baris Kutipan Pemasok'
    _order = 'quotation_id, sequence, id'

    quotation_id = fields.Many2one('pi.supplier.quotation', 'Kutipan', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='quotation_id.company_id', store=True)
    partner_id = fields.Many2one(related='quotation_id.partner_id', store=True, string='Pemasok', index=True)
    currency_id = fields.Many2one(related='quotation_id.currency_id', store=True, string='Mata Uang')
    quotation_state = fields.Selection(related='quotation_id.state', string='Status Kutipan', store=True)
    sequence = fields.Integer(default=10)
    product_tmpl_id = fields.Many2one('product.template', 'Produk', index=True, ondelete='restrict',
                                      help='Boleh produk Kandidat. Harga ini jadi harga beli yang sah hanya selama kutipan berlaku.')
    description_supplier = fields.Char('Uraian Menurut Pemasok', help='Nama/tipe persis seperti di dokumen pemasok.')
    supplier_sku = fields.Char('Kode Pemasok')
    min_qty = fields.Float('Jumlah Minimal (tingkat harga)', default=1.0,
                           help='Harga bertingkat = beberapa baris untuk produk yang sama dengan jumlah minimal berbeda.')
    moq = fields.Float('MOQ (minimal pesan)')
    unit_price = fields.Monetary('Harga / Unit', currency_field='currency_id', required=True)
    lead_time_days = fields.Integer('Lead Time (hari)')
    warranty_months = fields.Integer('Garansi (bulan)')
    warranty_text = fields.Char('Ketentuan Garansi')
    availability_note = fields.Char('Ketersediaan')
    ai_suggested = fields.Boolean('Hasil Ekstraksi AI', readonly=True, copy=False, help='Draf dari AI — wajib diperiksa manusia sebelum kutipan diverifikasi.')
    ai_checked = fields.Boolean('Sudah Saya Periksa', copy=False, help='Centang setelah angkanya Anda cocokkan dengan dokumen pemasok.')
    supplierinfo_id = fields.Many2one('product.supplierinfo', 'Harga Beli Tercatat', readonly=True, copy=False, ondelete='set null')

    _qty_positive = models.Constraint('CHECK(min_qty >= 0)', 'Jumlah minimal tidak boleh negatif.')
    _price_not_negative = models.Constraint('CHECK(unit_price >= 0)', 'Harga tidak boleh negatif.')

    @api.depends('quotation_id.name', 'product_tmpl_id', 'description_supplier')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s · %s' % (rec.quotation_id.name or '', rec.product_tmpl_id.name or rec.description_supplier or '')

    def _check_editable(self, quotations):
        if not is_internal(self.env) and quotations.filtered(lambda q: q.state != 'received'):
            raise UserError(self.env._('Baris kutipan yang sudah diverifikasi terkunci. Gunakan "Buat Revisi" pada kutipannya.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_editable(self.env['pi.supplier.quotation'].browse([v['quotation_id'] for v in vals_list if v.get('quotation_id')]))
        if not is_internal(self.env):
            for vals in vals_list:
                vals.pop('supplierinfo_id', None)
                if vals.get('ai_suggested'):
                    vals['ai_checked'] = False
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            self._check_editable(self.quotation_id)
            if 'supplierinfo_id' in vals:
                raise AccessError(self.env._('Tautan harga beli diatur sistem.'))
        return super().write(vals)

    def unlink(self):
        self._check_editable(self.quotation_id)
        return super().unlink()

    def action_create_analysis(self):
        """Baris kutipan → Analisis Biaya draf (jumlah dari MOQ/tingkat harga, berkas kutipan ikut). Tidak menduplikasi."""
        self.ensure_one()
        if not self.env.user.has_group(PURCHASING):
            raise AccessError(self.env._('Hanya peran Purchasing yang dapat membuat analisis biaya.'))
        if not self.product_tmpl_id:
            raise UserError(self.env._('Pilih produk pada baris ini lebih dulu.'))
        Analysis = self.env['pi.cost.analysis']
        found = Analysis.search([('quotation_line_id', '=', self.id), ('state', '!=', 'superseded')], order='id desc')
        analysis = found.filtered(lambda a: a.state == 'draft')[:1] or found[:1]
        if not analysis:
            analysis = Analysis.create({'quotation_line_id': self.id, 'qty': max(self.moq, self.min_qty, 1.0)})
        self.env['clickerp.smartfill.service'].copy_attachments(self.quotation_id, analysis)
        return {'type': 'ir.actions.act_window', 'res_model': 'pi.cost.analysis', 'res_id': analysis.id, 'view_mode': 'form',
                'views': [(False, 'form')]}

    # ------------------------------------------------------------------ sinkron product.supplierinfo
    def _sync_supplierinfo(self):
        """Kutipan terverifikasi → harga beli Odoo (rentang tanggal = masa berlaku kutipan)."""
        Info = self.env['product.supplierinfo'].sudo()
        for line in self.sudo():
            quote = line.quotation_id
            if not line.product_tmpl_id or quote.state in ('received', 'withdrawn', 'superseded'):
                continue
            tz = pi_timezone(self.env, quote.company_id)
            vals = {
                'partner_id': quote.partner_id.id, 'product_tmpl_id': line.product_tmpl_id.id, 'min_qty': line.min_qty,
                'price': line.unit_price, 'currency_id': quote.currency_id.id, 'delay': line.lead_time_days or 1,
                'product_name': line.description_supplier or False, 'product_code': line.supplier_sku or False,
                'date_start': utc_to_local(quote.valid_from, tz).date(),
                'date_end': utc_to_local(quote.valid_until - timedelta(seconds=1), tz).date(),
                'company_id': quote.company_id.id}
            if line.supplierinfo_id:
                internal(line.supplierinfo_id).write(vals)
            else:
                info = internal(Info).create({**vals, 'pi_quotation_line_id': line.id})
                internal(line).write({'supplierinfo_id': info.id})

    def _close_supplierinfo(self):
        """Kutipan ditarik/digantikan → harga beli Odoo ditutup (dihapus; riwayat ada di kutipan)."""
        for line in self.sudo():
            if line.supplierinfo_id:
                info = line.supplierinfo_id
                internal(line).write({'supplierinfo_id': False})
                internal(info).unlink()


class SupplierInfo(models.Model):
    _inherit = 'product.supplierinfo'

    pi_quotation_line_id = fields.Many2one('pi.supplier.quotation.line', 'Sumber Kutipan PI', readonly=True, copy=False, ondelete='set null',
                                           index=True, help='Harga beli ini dikelola kutipan pemasok. Ubah lewat kutipannya.')

    def _pi_guard(self):
        if not is_internal(self.env) and self.filtered('pi_quotation_line_id'):
            raise UserError(self.env._('Harga beli ini bersumber dari kutipan pemasok %s. Ubah lewat kutipannya (Buat Revisi), bukan di sini.',
                                       self.filtered('pi_quotation_line_id')[0].pi_quotation_line_id.quotation_id.display_name))

    def write(self, vals):
        if {'price', 'min_qty', 'date_start', 'date_end', 'partner_id', 'product_tmpl_id', 'currency_id', 'delay'} & set(vals):
            self._pi_guard()
        return super().write(vals)

    def unlink(self):
        self._pi_guard()
        return super().unlink()

    def copy_data(self, default=None):
        default = dict(default or {})
        default['pi_quotation_line_id'] = False
        return super().copy_data(default)
