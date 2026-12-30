"""Analisis biaya mendarat (DK-12 kurs dari tabel Odoo atau manual; DK-13 rincian bertahap) dan perluasan versi penawaran.

Perhitungan deterministik (semua dalam mata uang perusahaan, dibulatkan per komponen):
  nilai barang = jumlah × harga kutipan × kurs
  CIF          = nilai barang + freight + asuransi
  nilai impor  = CIF + bea masuk + cukai
  PPN impor dan PPh 22 dihitung dari nilai impor; keduanya (bawaan) TIDAK ikut biaya mendarat karena dapat dikreditkan,
  tetapi ikut "kas keluar". Semua pajak berlabel ASUMSI sampai divalidasi Finance."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_round

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, local_end_of_day_inclusive, pi_timezone

FINANCE = 'clickerp_pi_core.group_pi_finance'
COST = 'clickerp_pi_core.group_pi_cost'
PURCHASING = 'clickerp_pi_core.group_pi_purchasing'
KINDS = [('freight', 'Freight / Angkut'), ('insurance', 'Asuransi'), ('duty', 'Bea Masuk'), ('excise', 'Cukai'),
         ('vat_import', 'PPN Impor'), ('pph22', 'PPh 22 Impor'), ('handling', 'Biaya Lokal (gudang, pelabuhan, trucking)'),
         ('other', 'Lainnya')]
BASES = [('fixed', 'Nominal per pengiriman'), ('per_unit', 'Nominal per unit'), ('pct_goods', '% nilai barang'),
         ('pct_cif', '% CIF'), ('pct_import_value', '% nilai impor (CIF + bea + cukai)')]
PASS1, PASS2 = ('freight', 'insurance'), ('duty', 'excise')
NOT_CAPITALIZED = ('vat_import', 'pph22')
STATES = [('draft', 'Draf'), ('in_review', 'Ditinjau Finance'), ('approved', 'Disetujui'), ('superseded', 'Digantikan')]
SYSTEM_FIELDS = {'state', 'approval_request_id', 'approved_by', 'approved_at', 'submitter_id', 'basis_changed', 'fx_drift_flagged', 'name'}
LOCKED_OK = {'message_follower_ids', 'activity_ids', 'message_ids', 'message_main_attachment_id', 'note'}


class CostAnalysis(models.Model):
    _name = 'pi.cost.analysis'
    _description = 'Analisis Biaya'
    _inherit = ['pi.sourcing.approvable', 'mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Nomor', readonly=True, copy=False, default='Baru', index=True)
    quotation_line_id = fields.Many2one('pi.supplier.quotation.line', 'Baris Kutipan', required=True, ondelete='restrict', index=True,
                                        tracking=True, help='Harga beli sumber perhitungan. Boleh dari kutipan yang belum diverifikasi, tetapi hanya dasar biaya dari kutipan terverifikasi yang layak disetujui.')
    quotation_id = fields.Many2one(related='quotation_line_id.quotation_id', store=True, string='Kutipan')
    partner_id = fields.Many2one(related='quotation_line_id.partner_id', store=True, string='Pemasok')
    product_tmpl_id = fields.Many2one(related='quotation_line_id.product_tmpl_id', store=True, string='Produk', index=True)
    company_id = fields.Many2one(related='quotation_line_id.company_id', store=True, string='Perusahaan')
    quote_currency_id = fields.Many2one(related='quotation_line_id.currency_id', string='Mata Uang Kutipan')
    currency_id = fields.Many2one('res.currency', 'Mata Uang Perusahaan', related='company_id.currency_id', store=True)
    quote_unit_price = fields.Monetary('Harga Kutipan / Unit', related='quotation_line_id.unit_price', currency_field='quote_currency_id')
    qty = fields.Float('Jumlah Dasar Perhitungan', default=1.0, required=True,
                       help='Biaya per unit = total ÷ jumlah ini. Komponen "nominal per pengiriman" dibagi jumlah ini.')
    state = fields.Selection(STATES, 'Status', default='draft', required=True, readonly=True, copy=False, tracking=True, index=True)
    # --- kurs (DK-12)
    fx_mode = fields.Selection([('odoo', 'Tabel kurs ClickERP'), ('manual', 'Manual (Finance)')], 'Sumber Kurs', default='odoo', required=True,
                               help='Tabel kurs ClickERP terisi otomatis lewat Kurs Otomatis, atau diisi sendiri oleh Finance. Pilih Manual untuk kurs khusus dan tulis alasannya.')
    fx_date = fields.Date('Tanggal Kurs', default=fields.Date.context_today, required=True)
    fx_rate = fields.Float('Kurs ke Mata Uang Perusahaan', compute='_compute_fx_rate', store=True, readonly=False, digits=(16, 6),
                           help='1 unit mata uang kutipan = sekian unit mata uang perusahaan.')
    fx_manual_reason = fields.Char('Alasan Kurs Manual')
    fx_source = fields.Char('Sumber Kurs (keterangan)', compute='_compute_fx_source')
    fx_warning = fields.Char('Peringatan Kurs', compute='_compute_fx_warning')
    fx_drift_pct = fields.Float('Selisih Kurs Hari Ini %', compute='_compute_fx_drift', digits=(16, 2),
                                help='Kurs di tabel ClickERP hari ini dibanding kurs yang dipakai analisis ini.')
    fx_drift_flagged = fields.Boolean('Selisih Kurs Sudah Ditandai', readonly=True, copy=False)
    # --- komponen & hasil
    component_ids = fields.One2many('pi.cost.component', 'analysis_id', 'Komponen Biaya', copy=True)
    goods_value = fields.Monetary('Nilai Barang', compute='_compute_totals', store=True)
    cif_value = fields.Monetary('CIF', compute='_compute_totals', store=True)
    import_value = fields.Monetary('Nilai Impor', compute='_compute_totals', store=True)
    landed_total = fields.Monetary('Biaya Mendarat Total', compute='_compute_totals', store=True,
                                   help='Nilai barang + komponen yang ikut biaya. Inilah dasar biaya versi penawaran.')
    landed_per_unit = fields.Monetary('Biaya Mendarat / Unit', compute='_compute_totals', store=True)
    cash_total = fields.Monetary('Kas Keluar Total', compute='_compute_totals', store=True,
                                 help='Termasuk pajak yang dapat dikreditkan (PPN impor, PPh 22).')
    cash_per_unit = fields.Monetary('Kas Keluar / Unit', compute='_compute_totals', store=True)
    detail_level = fields.Selection([('basic', 'Dasar (harga × kurs)'), ('standard', 'Standar (angkut & biaya lokal)'),
                                     ('import', 'Impor lengkap (bea & pajak)')], 'Tingkat Rincian', compute='_compute_totals', store=True)
    assumption_count = fields.Integer('Komponen Berlabel Asumsi', compute='_compute_totals', store=True)
    valid_until_date = fields.Date('Biaya Berlaku Sampai', tracking=True,
                                   help='Kosong = ikut masa berlaku kutipan. Tidak boleh melewati masa berlaku kutipan.')
    validity_status = fields.Selection([('none', 'Belum diatur'), ('scheduled', 'Belum mulai'), ('valid', 'Berlaku'), ('expiring', 'Segera berakhir'),
                                        ('expired', 'Berakhir')], 'Masa Berlaku Biaya', compute='_compute_validity_status')
    basis_changed = fields.Boolean('Dasar Biaya Berubah', readonly=True, copy=False, tracking=True,
                                   help='Harga kutipan atau kurs berubah sejak analisis ini dibuat. Buat analisis baru sebelum dipakai ulang.')
    note = fields.Text('Catatan')

    # ------------------------------------------------------------------ kurs
    def _odoo_rate(self, date=None):
        self.ensure_one()
        quote, company = self.quote_currency_id, self.company_id
        if not quote or not company or quote == company.currency_id:
            return 1.0
        return quote._get_conversion_rate(quote, company.currency_id, company, date or self.fx_date or fields.Date.context_today(self))

    def _has_rate(self, date):
        self.ensure_one()
        quote = self.quote_currency_id
        if not quote or quote == self.company_id.currency_id:
            return True
        return bool(self.env['res.currency.rate'].sudo().search_count([('currency_id', '=', quote.id), ('name', '<=', date)]))

    @api.depends('fx_mode', 'fx_date', 'quote_currency_id', 'company_id')
    def _compute_fx_rate(self):
        for rec in self:
            if rec.fx_mode == 'odoo' or not rec.fx_rate:
                rec.fx_rate = rec._odoo_rate() if rec.quotation_line_id else 1.0

    @api.depends('fx_mode', 'fx_date', 'fx_rate', 'fx_manual_reason', 'quote_currency_id')
    def _compute_fx_source(self):
        for rec in self:
            if rec.quote_currency_id == rec.currency_id:
                rec.fx_source = self.env._('Satu mata uang; tanpa kurs.')
            elif rec.fx_mode == 'odoo':
                rec.fx_source = self.env._('Tabel kurs ClickERP per %s', rec.fx_date)
            else:
                rec.fx_source = self.env._('Manual: %s', rec.fx_manual_reason or '(alasan belum diisi)')

    @api.depends('fx_mode', 'fx_date', 'quote_currency_id')
    def _compute_fx_warning(self):
        for rec in self:
            warning = False
            if rec.quotation_line_id and rec.fx_mode == 'odoo' and not rec._has_rate(rec.fx_date):
                warning = self.env._('Tabel kurs ClickERP belum punya kurs %s sampai %s. Isi kurs di Keuangan & Akuntansi ▸ Konfigurasi ▸ Mata Uang, atau pilih kurs Manual.',
                                     rec.quote_currency_id.name, rec.fx_date)
            rec.fx_warning = warning

    @api.depends('fx_rate', 'fx_mode', 'quote_currency_id')
    def _compute_fx_drift(self):
        today = fields.Date.context_today(self)
        for rec in self:
            drift = 0.0
            if rec.quotation_line_id and rec.fx_rate and rec.quote_currency_id != rec.currency_id and rec._has_rate(today):
                drift = (rec._odoo_rate(today) - rec.fx_rate) / rec.fx_rate * 100
            rec.fx_drift_pct = drift

    # ------------------------------------------------------------------ perhitungan
    def _breakdown(self):
        """Rincian deterministik. Kunci komponen = recordset (juga untuk rekaman baru di formulir)."""
        self.ensure_one()
        cur = self.currency_id or self.company_id.currency_id or self.env.company.currency_id
        qty, fx = self.qty or 1.0, self.fx_rate or 1.0
        goods = cur.round(qty * (self.quotation_line_id.unit_price or 0.0) * fx)

        def to_company(component, amount):
            source = component.currency_id or cur
            if source == cur:
                return amount
            if source == self.quote_currency_id:
                return amount * fx
            return source._convert(amount, cur, self.company_id, self.fx_date, round=False)

        def amount_of(component, cif=0.0, imp=0.0):
            basis, value, rate = component.basis, component.amount or 0.0, (component.rate_pct or 0.0) / 100
            if basis == 'fixed':
                raw = to_company(component, value)
            elif basis == 'per_unit':
                raw = to_company(component, value * qty)
            elif basis == 'pct_goods':
                raw = goods * rate
            elif basis == 'pct_cif':
                raw = cif * rate
            else:
                raw = imp * rate
            return cur.round(raw)

        comps = self.component_ids.sorted(lambda c: (c.sequence, c.id if isinstance(c.id, int) else 0))
        amounts = {}
        for c in comps.filtered(lambda c: c.kind in PASS1):
            amounts[c] = amount_of(c)
        cif = goods + sum(amounts.values())
        for c in comps.filtered(lambda c: c.kind in PASS2):
            amounts[c] = amount_of(c, cif=cif)
        imp = cif + sum(v for c, v in amounts.items() if c.kind in PASS2)
        for c in comps.filtered(lambda c: c.kind not in PASS1 + PASS2):
            amounts[c] = amount_of(c, cif=cif, imp=imp)
        landed = goods + sum(v for c, v in amounts.items() if c.include_in_cost)
        cash = goods + sum(amounts.values())
        return {'goods': goods, 'cif': cif, 'import_value': imp, 'landed': cur.round(landed), 'cash': cur.round(cash), 'amounts': amounts}

    @api.depends('qty', 'fx_rate', 'quotation_line_id.unit_price', 'component_ids.kind', 'component_ids.basis', 'component_ids.amount',
                 'component_ids.rate_pct', 'component_ids.currency_id', 'component_ids.include_in_cost', 'component_ids.is_assumption',
                 'company_id', 'fx_date')
    def _compute_totals(self):
        for rec in self:
            data = rec._breakdown()
            qty = rec.qty or 1.0
            kinds = set(rec.component_ids.mapped('kind'))
            rec.goods_value, rec.cif_value, rec.import_value = data['goods'], data['cif'], data['import_value']
            rec.landed_total, rec.cash_total = data['landed'], data['cash']
            rec.landed_per_unit = float_round(data['landed'] / qty, precision_digits=2)
            rec.cash_per_unit = float_round(data['cash'] / qty, precision_digits=2)
            rec.detail_level = 'import' if kinds & {'duty', 'excise', 'vat_import', 'pph22'} else 'standard' if kinds else 'basic'
            rec.assumption_count = len(rec.component_ids.filtered('is_assumption'))

    def _compute_validity_status(self):
        now = self.env.cr.now()
        for rec in self:
            validity = rec._get_validity() if rec.id else False
            rec.validity_status = validity._status_at(now) if validity else 'none'
            if rec.validity_status in ('renewed', 'revoked'):
                rec.validity_status = 'expired'

    def _get_validity(self):
        self.ensure_one()
        return self.env['pi.validity'].sudo().search([('target_model', '=', self._name), ('target_id', '=', self.id), ('kind', '=', 'purchase_cost'),
                                                      ('is_current', '=', True)], limit=1)

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not is_internal(self.env):
                for name in SYSTEM_FIELDS:
                    vals.pop(name, None)
            if not vals.get('name') or vals['name'] == 'Baru':
                vals['name'] = self.env['ir.sequence'].next_by_code('pi.cost.analysis') or 'Baru'
        records = super().create(vals_list)
        for rec in records:
            if not rec.valid_until_date:
                super(CostAnalysis, rec).write({'valid_until_date': rec.quotation_id.valid_until_date})
        records._sync_validity()
        return records

    def write(self, vals):
        if not is_internal(self.env):
            if SYSTEM_FIELDS & set(vals):
                raise AccessError(self.env._('Status dan jejak persetujuan analisis biaya diubah lewat tombol alur, bukan diedit langsung.'))
            locked = self.filtered(lambda r: r.state != 'draft')
            if locked and set(vals) - LOCKED_OK:
                raise UserError(self.env._('Analisis %s sudah diajukan/disetujui sehingga terkunci. Gunakan "Buat Analisis Baru".', locked[0].display_name))
        res = super().write(vals)
        if 'valid_until_date' in vals:
            self._sync_validity()
        return res

    def unlink(self):
        if any(r.state != 'draft' or r.approval_request_id for r in self):
            raise UserError(self.env._('Analisis yang pernah diajukan tidak dapat dihapus; riwayat biaya harus tetap ada.'))
        self.env['pi.validity'].sudo().search([('target_model', '=', self._name), ('target_id', 'in', self.ids)]).unlink()
        return super().unlink()

    @api.constrains('valid_until_date', 'quotation_line_id')
    def _check_validity_within_quotation(self):
        for rec in self:
            limit = rec.quotation_id.valid_until_date
            if rec.valid_until_date and limit and rec.valid_until_date > limit:
                raise ValidationError(self.env._('Biaya tidak boleh berlaku lebih lama dari kutipan pemasok (sampai %s). Pilih tanggal yang sama atau lebih awal.', limit))

    @api.constrains('qty')
    def _check_qty(self):
        for rec in self:
            if rec.qty <= 0:
                raise ValidationError(self.env._('Jumlah dasar perhitungan harus lebih dari nol.'))

    def _sync_validity(self):
        Validity = self.env['pi.validity'].sudo()
        for rec in self:
            if not rec.valid_until_date or rec.state == 'superseded':
                continue
            tz = pi_timezone(self.env, rec.company_id)
            vals = {'valid_from': self.env.cr.now() if not rec.create_date else rec.create_date, 'end_mode': 'end_of_day_inclusive',
                    'valid_until': local_end_of_day_inclusive(rec.valid_until_date, tz), 'source': rec.display_name,
                    'responsible_id': self.env.uid}
            current = rec._get_validity()
            if current:
                current.write({k: v for k, v in vals.items() if k != 'valid_from'})
            else:
                Validity.create({'kind': 'purchase_cost', 'target_model': rec._name, 'target_id': rec.id, 'company_id': rec.company_id.id, **vals})

    # ------------------------------------------------------------------ alur
    def _require(self, group, label):
        if not self.env.user.has_group(group):
            raise AccessError(self.env._('Hanya peran %s yang dapat melakukan ini.', label))

    def action_submit(self):
        self._require(PURCHASING, 'Purchasing')
        self.check_access('write')
        for rec in self:
            if rec.state != 'draft':
                raise UserError(self.env._('Hanya analisis berstatus Draf yang dapat diajukan.'))
            if rec.fx_mode == 'manual' and not (rec.fx_manual_reason or '').strip():
                raise UserError(self.env._('Kurs manual perlu alasan. Isi "Alasan Kurs Manual", lalu ajukan.'))
            if rec.fx_warning:
                raise UserError(rec.fx_warning)
            if rec.quotation_id.state in ('withdrawn', 'superseded') or rec.quotation_id.effective_state == 'expired':
                raise UserError(self.env._('Kutipan sumber (%s) sudah tidak berlaku. Gunakan kutipan terbaru lalu buat analisis baru.', rec.quotation_id.display_name))
            if not rec.valid_until_date:
                raise UserError(self.env._('Isi "Biaya Berlaku Sampai" lebih dulu.'))
            if rec.quotation_id.state == 'received':
                raise UserError(self.env._('Kutipan sumber belum diverifikasi. Verifikasi kutipan "%s" lebih dulu.', rec.quotation_id.display_name))
            rec._sync_validity()
            rec._submit_approval()
        return True

    def action_new_analysis(self):
        """Salinan draf dari analisis terkunci (harga/kurs terbaru)."""
        self.ensure_one()
        self.check_access('create')
        draft = self.search([('quotation_line_id', '=', self.quotation_line_id.id), ('state', '=', 'draft')], limit=1)
        if not draft:
            draft = self.copy({'fx_date': fields.Date.context_today(self), 'valid_until_date': self.quotation_id.valid_until_date})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': draft.id, 'view_mode': 'form'}

    def action_copy_last_components(self):
        """Salin komponen biaya dari analisis terakhir (pemasok yang sama didahulukan) ke analisis draf yang masih kosong."""
        self.ensure_one()
        self.check_access('write')
        if self.state != 'draft' or self.component_ids:
            raise UserError(self.env._('Komponen hanya dapat disalin ke analisis draf yang masih kosong.'))
        domain = [('id', '!=', self.id), ('component_ids', '!=', False), ('company_id', '=', self.company_id.id)]
        source = (self.search(domain + [('partner_id', '=', self.partner_id.id)], order='id desc', limit=1)
                  or self.search(domain, order='id desc', limit=1))
        if not source:
            raise UserError(self.env._('Belum ada analisis lain yang komponennya dapat disalin. Tambahkan komponen secara manual.'))
        for component in source.component_ids:
            component.copy({'analysis_id': self.id})
        self.message_post(body=self.env._('Komponen biaya disalin dari %s. Periksa nominal dan tarifnya.', source.display_name))
        return True

    def action_create_version(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pakai di Versi Penawaran'), 'res_model': 'pi.cost.to.version',
                'view_mode': 'form', 'target': 'new', 'context': {'default_analysis_id': self.id}}

    # ------------------------------------------------------------------ hook persetujuan (Finance)
    def _approval_group(self):
        return FINANCE

    def _approval_category(self):
        return 'clickerp_pi_sourcing.pi_category_cost'

    def _approval_amount(self):
        return self.landed_total

    def _approval_missing_approver_message(self):
        return self.env._('Belum ada anggota Finance selain Anda. Tambahkan pengguna ke peran "PI — Finance (Biaya & Margin)" di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.')

    def _on_approved(self, request, actor):
        for old in self.search([('quotation_line_id', '=', self.quotation_line_id.id), ('state', '=', 'approved'), ('id', '!=', self.id)]):
            internal(old).write({'state': 'superseded'})
        internal(self).write({'state': 'approved'})
        self.env['pi.decision']._log(
            'cost_approval', self, 'approved', self.env._('%s disetujui', self.display_name), approval=request, user=actor,
            evidence={'landed_per_unit': self.landed_per_unit, 'fx_rate': self.fx_rate, 'fx_source': self.fx_source,
                      'detail_level': self.detail_level, 'assumptions': self.assumption_count, 'quotation': self.quotation_id.name})
        self.env['clickerp.domain.event']._emit('pi.cost.approved', self, {'product_tmpl_id': self.product_tmpl_id.id},
                                                key=f'pi.cost.approved:{self.id}')

    def _on_refused(self, request, actor):
        internal(self).write({'state': 'draft', 'approval_request_id': False})
        self.env['pi.decision']._log('cost_approval', self, 'refused', self.env._('%s ditolak', self.display_name), approval=request, user=actor)
        self.message_post(body=self.env._('Persetujuan biaya ditolak oleh %s. Perbaiki lalu ajukan lagi.', actor.name))

    def _on_cancelled(self, request):
        internal(self).write({'state': 'draft', 'approval_request_id': False})

    # ------------------------------------------------------------------ pemeriksa selisih kurs
    @api.model
    def _cron_check_fx_drift(self):
        threshold = self.env['ir.config_parameter'].sudo().get_float('clickerp_pi_sourcing.fx_drift_pct')
        if threshold <= 0:
            return
        for rec in self.sudo().search([('state', '=', 'approved'), ('fx_drift_flagged', '=', False)]):
            if rec.validity_status not in ('valid', 'expiring') or rec.fx_mode != 'odoo':
                continue
            if abs(rec.fx_drift_pct) > threshold:
                internal(rec).write({'fx_drift_flagged': True})
                self.env['clickerp.domain.event']._emit(
                    'pi.cost.changed', rec, {'reason': self.env._('Kurs bergeser %.2f%% dari asumsi', rec.fx_drift_pct)},
                    key=f'pi.cost.changed:{rec.id}:fx')
                if rec.fx_drift_pct > 0:
                    rec._emit_landed_raised(rec.fx_drift_pct, 'kurs')


class CostComponent(models.Model):
    _name = 'pi.cost.component'
    _description = 'Komponen Biaya Mendarat'
    _order = 'analysis_id, sequence, id'

    analysis_id = fields.Many2one('pi.cost.analysis', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='analysis_id.company_id', store=True)
    analysis_state = fields.Selection(related='analysis_id.state', string='Status Analisis')
    sequence = fields.Integer(default=10)
    kind = fields.Selection(KINDS, 'Jenis', required=True, default='freight')
    label = fields.Char('Keterangan', help='Mis. "Freight laut Shanghai–Tanjung Priok" atau "Tarif HS 9027.80".')
    basis = fields.Selection(BASES, 'Dasar Hitung', required=True, default='fixed')
    amount = fields.Float('Nominal', digits=(16, 2), help='Dipakai untuk dasar "Nominal". Mata uang pada kolom berikutnya.')
    currency_id = fields.Many2one('res.currency', 'Mata Uang Nominal', help='Kosong = mata uang perusahaan.')
    rate_pct = fields.Float('Tarif %', digits=(16, 4), help='Dipakai untuk dasar berbasis persen.')
    include_in_cost = fields.Boolean('Ikut Biaya Mendarat', compute='_compute_include', store=True, readonly=False,
                                     help='PPN impor dan PPh 22 bawaannya tidak ikut karena dapat dikreditkan. Finance dapat mengubah.')
    is_assumption = fields.Boolean('Asumsi (belum divalidasi Finance)', default=True,
                                   help='Biarkan tercentang untuk tarif yang belum dipastikan. Hilangkan centang setelah dibuktikan (PIB/invoice).')
    amount_company = fields.Float('Nilai (Mata Uang Perusahaan)', compute='_compute_amount_company', digits=(16, 2))
    note = fields.Char('Dasar/Bukti')

    @api.depends('kind')
    def _compute_include(self):
        for rec in self:
            rec.include_in_cost = rec.kind not in NOT_CAPITALIZED

    @api.depends('kind', 'basis', 'amount', 'rate_pct', 'currency_id', 'analysis_id.fx_rate', 'analysis_id.qty',
                 'analysis_id.quotation_line_id.unit_price', 'analysis_id.component_ids.kind', 'analysis_id.component_ids.basis',
                 'analysis_id.component_ids.amount', 'analysis_id.component_ids.rate_pct')
    def _compute_amount_company(self):
        for rec in self:
            analysis = rec.analysis_id
            rec.amount_company = analysis._breakdown()['amounts'].get(rec, 0.0) if analysis and analysis.quotation_line_id else 0.0

    @api.constrains('kind', 'basis')
    def _check_basis(self):
        for rec in self:
            if rec.kind in PASS1 and rec.basis in ('pct_cif', 'pct_import_value'):
                raise ValidationError(self.env._('%s tidak boleh dihitung dari CIF/nilai impor (CIF sendiri memuatnya). Pakai nominal atau %% nilai barang.', dict(KINDS)[rec.kind]))
            if rec.kind in PASS2 and rec.basis == 'pct_import_value':
                raise ValidationError(self.env._('%s tidak boleh dihitung dari nilai impor (nilai impor memuatnya). Pakai %% CIF atau nominal.', dict(KINDS)[rec.kind]))

    @api.onchange('kind')
    def _onchange_kind(self):
        params = self.env['ir.config_parameter'].sudo()
        defaults = {'duty': ('pct_cif', 0.0), 'excise': ('pct_cif', 0.0),
                    'vat_import': ('pct_import_value', params.get_float('clickerp_pi_sourcing.default_ppn_pct', 11.0)),
                    'pph22': ('pct_import_value', params.get_float('clickerp_pi_sourcing.default_pph22_pct', 2.5))}
        for rec in self:
            if rec.kind in defaults:
                basis, rate = defaults[rec.kind]
                rec.basis = basis
                rec.rate_pct = rec.rate_pct or rate   # isian pengguna tidak ditimpa
            elif rec.basis in ('pct_cif', 'pct_import_value'):
                rec.basis = 'fixed'

    def _check_editable(self, analyses):
        if not is_internal(self.env) and analyses.filtered(lambda a: a.state != 'draft'):
            raise UserError(self.env._('Komponen analisis yang sudah diajukan/disetujui terkunci. Buat analisis baru.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_editable(self.env['pi.cost.analysis'].browse([v['analysis_id'] for v in vals_list if v.get('analysis_id')]))
        return super().create(vals_list)

    def write(self, vals):
        self._check_editable(self.analysis_id)
        return super().write(vals)

    def unlink(self):
        self._check_editable(self.analysis_id)
        return super().unlink()


class OfferVersion(models.Model):
    _inherit = 'pi.offer.version'

    quotation_line_id = fields.Many2one('pi.supplier.quotation.line', 'Baris Kutipan Sumber', groups=COST, readonly=True, copy=False, ondelete='set null')
    cost_analysis_id = fields.Many2one('pi.cost.analysis', 'Analisis Biaya Sumber', groups=COST, readonly=True, copy=False, ondelete='restrict',
                                       help='Biaya pada versi ini berasal dari analisis ini. Perubahan harga kutipan atau kurs akan meminta revalidasi.')
    cost_basis_state = fields.Char('Status Dasar Biaya', compute='_compute_cost_basis_state', groups=COST)

    @api.depends('cost_analysis_id.state', 'cost_analysis_id.basis_changed', 'cost_analysis_id.validity_status')
    def _compute_cost_basis_state(self):
        for rec in self:
            analysis = rec.sudo().cost_analysis_id
            if not analysis:
                rec.cost_basis_state = False
            elif analysis.basis_changed:
                rec.cost_basis_state = self.env._('Dasar biaya berubah — perlu revalidasi')
            else:
                rec.cost_basis_state = dict(analysis._fields['validity_status'].selection).get(analysis.validity_status)

    def action_submit(self):
        for rec in self.sudo():
            analysis = rec.cost_analysis_id
            if analysis and analysis.state != 'approved':
                raise UserError(self.env._('Biaya versi ini bersumber dari analisis "%s" yang belum disetujui Finance. '
                                           'Harga jual baru bisa diajukan setelah biaya disetujui (Biaya dulu, baru Harga).', analysis.display_name))
            if analysis and analysis.basis_changed:
                raise UserError(self.env._('Dasar biaya (%s) sudah berubah. Buat analisis baru, setujui, lalu perbarui versi ini.', analysis.display_name))
        return super().action_submit()

    def _sod_applies(self):
        self.ensure_one()
        threshold = self.env['ir.config_parameter'].sudo().get_float('clickerp_pi_sourcing.sod_min_amount')
        return self.selling_price >= threshold

    def _clickerp_on_approval(self, request, state):
        """Pemisahan tugas: orang yang menyetujui biaya tidak boleh menyetujui harga jual atas biaya yang sama
        (batas nilai pada pengaturan Sourcing; 0 = selalu)."""
        rec = self.sudo()
        if state == 'approved' and rec.state == 'in_review' and rec.cost_analysis_id and rec._sod_applies():
            if rec.cost_analysis_id.approved_by == self.env.user:
                raise UserError(self.env._('Anda sudah menyetujui biaya (%s) untuk versi ini. Harga jualnya harus disetujui orang lain '
                                           '(pemisahan tugas Biaya dan Harga).', rec.cost_analysis_id.display_name))
        return super()._clickerp_on_approval(request, state)
