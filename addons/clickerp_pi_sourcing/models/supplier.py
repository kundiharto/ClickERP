"""Profil pemasok: peran, merek yang dilayani, persetujuan pemasok, risiko, dan kinerja (dihitung, bukan input)."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

PURCHASING = 'clickerp_pi_core.group_pi_purchasing'
SUPPLIER_APPROVER_GROUP = 'purchase.group_purchase_manager'
APPROVAL_STATES = [('draft', 'Draf'), ('under_review', 'Ditinjau'), ('approved', 'Disetujui'), ('suspended', 'Ditangguhkan'),
                   ('rejected', 'Ditolak')]
SYSTEM_FIELDS = {'approval_request_id', 'submitter_id', 'approved_by', 'approved_at', 'state', 'state_reason'}


class SupplierRole(models.Model):
    _name = 'pi.supplier.role'
    _description = 'Peran Pemasok'
    _order = 'sequence, name'

    name = fields.Char('Peran', required=True, translate=True)
    code = fields.Char('Kode', required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _code_unique = models.Constraint('unique(code)', 'Kode peran pemasok harus unik.')


class SupplierProfile(models.Model):
    _name = 'pi.supplier.profile'
    _description = 'Profil Pemasok'
    _inherit = ['pi.sourcing.approvable', 'mail.thread', 'mail.activity.mixin']
    _order = 'partner_id'

    partner_id = fields.Many2one('res.partner', 'Pemasok', required=True, ondelete='cascade', index=True, tracking=True,
                                 help='Identitas pemasok tetap di Kontak. Profil ini menambah peran, otorisasi merek, risiko, dan persetujuan.')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    role_ids = fields.Many2many('pi.supplier.role', string='Peran',
                                help='Pemasok, distributor, agen, atau penjual resmi. Boleh lebih dari satu.')
    manufacturer_ids = fields.Many2many('pi.manufacturer', string='Merek yang Resmi Dilayani',
                                        help='Merek yang boleh dijual pemasok ini. Simpan dokumen otorisasinya di tab Dokumen.')
    state = fields.Selection(APPROVAL_STATES, 'Status Persetujuan', default='draft', required=True, readonly=True, copy=False,
                             tracking=True, index=True, help='Hanya pemasok Disetujui yang kutipannya boleh jadi dasar penawaran (bila gerbang pemasok diaktifkan).')
    state_reason = fields.Text('Alasan Status Terakhir', readonly=True, copy=False)
    risk_level = fields.Selection([('low', 'Rendah'), ('medium', 'Sedang'), ('high', 'Tinggi')], 'Tingkat Risiko', default='medium', tracking=True)
    risk_notes = fields.Text('Catatan Risiko', help='Mis. ketergantungan satu pabrik, riwayat keterlambatan, status legalitas.')
    default_payment_term_id = fields.Many2one('account.payment.term', 'Syarat Bayar Bawaan')
    default_currency_id = fields.Many2one('res.currency', 'Mata Uang Bawaan')
    verification_ids = fields.One2many('pi.verification', 'supplier_profile_id', 'Verifikasi Pemasok')
    latest_verification_result = fields.Selection([('none', 'Belum ada'), ('pending', 'Menunggu'), ('passed', 'Lulus'),
                                                   ('passed_with_conditions', 'Lulus Bersyarat'), ('failed', 'Gagal')],
                                                  'Verifikasi Terakhir', compute='_compute_latest_verification')
    quotation_count = fields.Integer('Kutipan', compute='_compute_quotation_count')
    duplicate_note = fields.Text('Kemungkinan Duplikat', compute='_compute_duplicate_note',
                                 help='Kontak lain yang mirip dengan pemasok ini (nama, NPWP, alamat). Periksa sebelum menyetujui.')
    # kinerja: dihitung dari data transaksi 12 bulan terakhir
    perf_receipts = fields.Integer('Penerimaan (12 bln)', compute='_compute_performance')
    perf_otd_pct = fields.Float('Tepat Waktu %', compute='_compute_performance', aggregator='avg',
                                help='Penerimaan barang selesai yang tiba sebelum/pada tenggatnya. Dihitung dari transfer penerimaan, bukan diisi.')
    perf_quality_pct = fields.Float('Lulus Mutu %', compute='_compute_performance', aggregator='avg',
                                    help='Pemeriksaan mutu penerimaan yang lulus (bila modul Mutu dipakai). Kosong bila belum ada pemeriksaan.')
    perf_price_accuracy_pct = fields.Float('Harga Sesuai Kutipan %', compute='_compute_performance', aggregator='avg',
                                           help='Baris pembelian yang harganya tidak lebih dari kutipan yang berlaku saat itu (toleransi 2%).')
    perf_note = fields.Char('Catatan Kinerja', compute='_compute_performance')
    active = fields.Boolean(default=True)

    _partner_company_unique = models.Constraint('unique(partner_id, company_id)', 'Pemasok ini sudah punya profil di perusahaan ini.')

    @api.depends('partner_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = rec.partner_id.display_name or ''

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            for vals in vals_list:
                for name in SYSTEM_FIELDS:
                    vals.pop(name, None)
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env) and SYSTEM_FIELDS & set(vals):
            raise AccessError(self.env._('Status dan jejak persetujuan pemasok diubah lewat tombol alur, bukan diedit langsung.'))
        return super().write(vals)

    # ------------------------------------------------------------------ hitungan
    @api.depends('verification_ids.result', 'verification_ids.verified_at')
    def _compute_latest_verification(self):
        for rec in self:
            latest = rec.sudo().verification_ids.sorted(lambda v: (v.verified_at or fields.Datetime.now(), v.id), reverse=True)[:1]
            rec.latest_verification_result = latest.result if latest else 'none'

    def _compute_quotation_count(self):
        data = self.env['pi.supplier.quotation']._read_group([('partner_id', 'in', self.partner_id.ids)], ['partner_id'], ['__count'])
        counts = {partner.id: count for partner, count in data}
        for rec in self:
            rec.quotation_count = counts.get(rec.partner_id.id, 0)

    def _compute_duplicate_note(self):
        service = self.env['partner.dedupe.service']
        for rec in self:
            note = False
            if rec.partner_id:
                try:
                    candidates = service.find_candidates(rec.partner_id._dedupe_payload(), exclude_id=rec.partner_id.id,
                                                         company_id=rec.company_id.id)
                except Exception:  # noqa: BLE001 - peringatan tambahan; tidak boleh menggagalkan tampilan profil
                    candidates = []
                note = '\n'.join('%s (skor %s): %s' % (c['name'], round(c['score']), ', '.join(c['matched_reasons']))
                                 for c in candidates) or False
            rec.duplicate_note = note

    def _compute_performance(self):
        since = fields.Datetime.now() - timedelta(days=365)
        Picking = self.env['stock.picking'].sudo()
        has_quality = 'clickerp.quality.check' in self.env
        for rec in self:
            pickings = Picking.search([('partner_id', 'child_of', rec.partner_id.commercial_partner_id.id), ('picking_type_code', '=', 'incoming'),
                                       ('state', '=', 'done'), ('date_done', '>=', since)])
            rec.perf_receipts = len(pickings)
            on_time = pickings.filtered(lambda p: p.date_done <= (p.date_deadline or p.scheduled_date))
            rec.perf_otd_pct = len(on_time) * 100.0 / len(pickings) if pickings else 0.0
            quality = 0.0
            if has_quality and pickings:
                checks = self.env['clickerp.quality.check'].sudo().search([('picking_id', 'in', pickings.ids), ('quality_state', '!=', 'none')])
                quality = len(checks.filtered(lambda c: c.quality_state == 'pass')) * 100.0 / len(checks) if checks else 0.0
            rec.perf_quality_pct = quality
            rec.perf_price_accuracy_pct = rec._price_accuracy(since)
            rec.perf_note = False if pickings else self.env._('Belum ada penerimaan selesai dalam 12 bulan.')

    def _price_accuracy(self, since):
        self.ensure_one()
        lines = self.env['purchase.order.line'].sudo().search([
            ('partner_id', 'child_of', self.partner_id.commercial_partner_id.id), ('state', 'in', ('purchase', 'done')),
            ('order_id.date_order', '>=', since), ('product_id', '!=', False)])
        compared = within = 0
        for line in lines:
            quote = self.env['pi.supplier.quotation.line'].sudo().search([
                ('quotation_id.partner_id', '=', self.partner_id.id), ('product_tmpl_id', '=', line.product_id.product_tmpl_id.id),
                ('quotation_id.state', 'in', ('verified', 'valid', 'expiring', 'expired', 'superseded')),
                ('quotation_id.valid_from', '<=', line.order_id.date_order), ('quotation_id.valid_until', '>', line.order_id.date_order),
                ('min_qty', '<=', line.product_qty)], order='min_qty desc', limit=1)
            if not quote:
                continue
            compared += 1
            price = line.currency_id._convert(line.price_unit, quote.currency_id, line.company_id, line.order_id.date_order, round=False)
            if price <= quote.unit_price * 1.02:
                within += 1
        return within * 100.0 / compared if compared else 0.0

    # ------------------------------------------------------------------ alur persetujuan pemasok
    def _check_purchasing(self):
        if not self.env.user.has_group(PURCHASING):
            raise AccessError(self.env._('Hanya peran Purchasing yang dapat mengelola persetujuan pemasok.'))

    def action_start_review(self):
        """Draf → Ditinjau: buat verifikasi pemasok (daftar periksa) bila belum ada yang menunggu."""
        self._check_purchasing()
        self.check_access('write')
        for rec in self:
            if rec.state not in ('draft', 'suspended', 'rejected'):
                raise UserError(self.env._('Pemasok %s tidak sedang Draf/Ditangguhkan/Ditolak.', rec.display_name))
            internal(rec).write({'state': 'under_review'})
            if not rec.sudo().verification_ids.filtered(lambda v: v.result == 'pending'):
                self.env['pi.verification'].create({'kind': 'supplier', 'supplier_profile_id': rec.id,
                                                    'company_id': rec.company_id.id})
        return True

    def action_open_verification(self):
        self.ensure_one()
        pending = self.sudo().verification_ids.filtered(lambda v: v.result == 'pending')[:1]
        domain = [('supplier_profile_id', '=', self.id)]
        if pending:
            return {'type': 'ir.actions.act_window', 'res_model': 'pi.verification', 'res_id': pending.id, 'view_mode': 'form'}
        return {'type': 'ir.actions.act_window', 'name': self.env._('Verifikasi Pemasok'), 'res_model': 'pi.verification',
                'view_mode': 'list,form', 'domain': domain, 'context': {'default_kind': 'supplier', 'default_supplier_profile_id': self.id}}

    def action_submit_approval(self):
        self._check_purchasing()
        self.check_access('write')
        for rec in self:
            if rec.state != 'under_review':
                raise UserError(self.env._('Mulai tinjauan dulu dengan tombol "Mulai Tinjauan".'))
            if rec.latest_verification_result not in ('passed', 'passed_with_conditions'):
                raise UserError(self.env._('Verifikasi pemasok belum lulus. Selesaikan daftar periksa lewat "Buka Verifikasi", '
                                           'lalu ajukan persetujuan.'))
            rec._submit_approval()
        return True

    def action_open_suspend(self):
        """Tombol Tangguhkan: tanyakan alasannya dan perlihatkan order yang masih terbuka."""
        self.ensure_one()
        self._check_purchasing()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tangguhkan Pemasok'), 'res_model': 'pi.supplier.suspend', 'views': [[False, 'form']],
                'target': 'new', 'context': {'default_profile_id': self.id}}

    def action_suspend(self):
        self._check_purchasing()
        self.check_access('write')
        for rec in self:
            if rec.state != 'approved':
                raise UserError(self.env._('Hanya pemasok Disetujui yang dapat ditangguhkan.'))
            reason = (self.env.context.get('pi_reason') or '').strip()
            if not reason:
                raise UserError(self.env._('Alasan menangguhkan belum diisi. Klik “Tangguhkan” di profilnya, lalu tulis alasannya.'))
            internal(rec).write({'state': 'suspended', 'state_reason': reason})
            self.env['pi.decision']._log('supplier_approval', rec, 'suspended', self.env._('Pemasok %s ditangguhkan', rec.display_name), reason=reason)
            self.env['clickerp.domain.event']._emit('pi.supplier.suspended', rec, {'partner_id': rec.partner_id.id},
                                                    key=f'pi.supplier.suspended:{rec.id}:{self.env.cr.now().isoformat()}')
        return True

    # ------------------------------------------------------------------ hook persetujuan
    def _approval_group(self):
        return SUPPLIER_APPROVER_GROUP

    def _approval_category(self):
        return 'clickerp_pi_sourcing.pi_category_supplier'

    def _approval_pending_state(self):
        return 'under_review'

    def _approval_missing_approver_message(self):
        return self.env._('Belum ada Manajer Purchasing selain Anda untuk menyetujui pemasok. Tambahkan '
                          'pengguna ke grup Purchase "Manajer" di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.')

    def _on_approved(self, request, actor):
        internal(self).write({'state': 'approved', 'state_reason': False})
        self.env['pi.decision']._log('supplier_approval', self, 'approved', self.env._('Pemasok %s disetujui', self.display_name),
                                     approval=request, user=actor)
        self.env['clickerp.domain.event']._emit('pi.supplier.approved', self, {'partner_id': self.partner_id.id},
                                                key=f'pi.supplier.approved:{self.id}:{request.id}')

    def _on_refused(self, request, actor):
        internal(self).write({'approval_request_id': False, 'state': 'under_review'})
        self.env['pi.decision']._log('supplier_approval', self, 'refused', self.env._('Pemasok %s ditolak', self.display_name),
                                     approval=request, user=actor)
        self.message_post(body=self.env._('Persetujuan ditolak oleh %s. Perbaiki verifikasi lalu ajukan lagi.', actor.name))

    def _on_cancelled(self, request):
        internal(self).write({'approval_request_id': False})
