"""Discovery Request: permintaan pencarian produk ke Purchasing (satu permintaan boleh melayani banyak inquiry serupa)
dan Bangku Kerja Sourcing (perbandingan kandidat: pemasok × biaya × lead time × garansi × verifikasi)."""
import re
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.clickerp_pi_core.models.events import on_event
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

PURCHASING = 'clickerp_pi_core.group_pi_purchasing'
STATES = [('new', 'Baru'), ('searching', 'Mencari'), ('candidates_found', 'Kandidat Ditemukan'), ('verifying', 'Verifikasi'),
          ('resolved', 'Selesai'), ('cannot_fulfill', 'Tidak Bisa Dipenuhi'), ('cancelled', 'Dibatalkan')]
OPEN = ('new', 'searching', 'candidates_found', 'verifying')
SYSTEM_FIELDS = {'state', 'resolved_at', 'selected_product_id', 'name', 'normalized_key', 'task_id'}


def normalize_key(text):
    return ' '.join(re.findall(r'\w+', (text or '').lower()))


class DiscoveryRequest(models.Model):
    _name = 'pi.discovery.request'
    _description = 'Permintaan Discovery'
    _inherit = ['pi.owner.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, due_date, id desc'

    name = fields.Char('Nomor', readonly=True, copy=False, default='Baru', index=True)
    requirement_summary = fields.Text('Yang Dicari', required=True, tracking=True,
                                      help='Tulis produk/jasa yang dicari beserta persyaratan pentingnya (merek, spesifikasi, standar).')
    normalized_key = fields.Char(index=True, readonly=True, copy=False)
    state = fields.Selection(STATES, 'Status', default='new', required=True, readonly=True, copy=False, tracking=True, index=True)
    priority = fields.Selection([('0', 'Biasa'), ('1', 'Mendesak')], 'Prioritas', default='0')
    owner_id = fields.Many2one('res.users', 'Penanggung Jawab (Purchasing)', domain=[('share', '=', False)], tracking=True)
    due_date = fields.Date('Tenggat', tracking=True, help='Bawaan: tenggat inquiry dikurangi 3 hari.')
    origin_ids = fields.One2many('pi.discovery.origin', 'discovery_id', 'Asal Permintaan', readonly=True)
    origin_count = fields.Integer('Jumlah Permintaan', compute='_compute_origin_count')
    option_ids = fields.One2many('pi.discovery.option', 'discovery_id', 'Kandidat & Perbandingan', copy=False)
    candidate_ids = fields.Many2many('product.template', compute='_compute_candidates', string='Produk Kandidat')
    selected_option_id = fields.Many2one('pi.discovery.option', 'Pilihan', compute='_compute_selected')
    selected_product_id = fields.Many2one('product.template', 'Produk Terpilih', readonly=True, copy=False)
    resolution = fields.Selection([('found', 'Produk yang diminta ditemukan'), ('alternative', 'Alternatif ditemukan'), ('none', 'Tidak ditemukan')],
                                  'Hasil', copy=False, tracking=True,
                                  help='Isi sebelum "Selesaikan": produk yang diminta ditemukan, atau hanya alternatif.')
    resolution_note = fields.Text('Catatan Hasil', copy=False, help='Wajib bila tidak dapat dipenuhi atau dibatalkan.')
    resolved_at = fields.Datetime('Selesai Pada', readonly=True, copy=False)
    task_id = fields.Many2one('project.task', 'Tugas Purchasing', readonly=True, copy=False)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)

    @api.depends('name', 'requirement_summary')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s · %s' % (rec.name or '', (rec.requirement_summary or '').splitlines()[0][:60] if rec.requirement_summary else '')

    def _compute_origin_count(self):
        for rec in self:
            rec.origin_count = len(rec.origin_ids)

    @api.depends('option_ids.product_tmpl_id')
    def _compute_candidates(self):
        for rec in self:
            rec.candidate_ids = rec.option_ids.product_tmpl_id

    @api.depends('option_ids.decision')
    def _compute_selected(self):
        for rec in self:
            rec.selected_option_id = rec.option_ids.filtered(lambda o: o.decision == 'selected')[:1]

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not is_internal(self.env):
                for name in SYSTEM_FIELDS:
                    vals.pop(name, None)
            if not vals.get('name') or vals['name'] == 'Baru':
                vals['name'] = self.env['ir.sequence'].next_by_code('pi.discovery.request') or 'Baru'
            vals['normalized_key'] = normalize_key(self._first_line(vals.get('requirement_summary')))
        return super().create(vals_list)

    @staticmethod
    def _first_line(text):
        lines = (text or '').strip().splitlines()
        return lines[0] if lines else ''

    def write(self, vals):
        if not is_internal(self.env) and SYSTEM_FIELDS & set(vals):
            raise AccessError(self.env._('Status discovery diubah lewat tombol alur, bukan diedit langsung.'))
        if 'requirement_summary' in vals:
            vals = dict(vals, normalized_key=normalize_key(self._first_line(vals['requirement_summary'])))
        return super().write(vals)

    # ------------------------------------------------------------------ alur
    def _require_purchasing(self):
        if not self.env.user.has_group(PURCHASING):
            raise AccessError(self.env._('Hanya peran Purchasing yang dapat mengerjakan discovery.'))
        self.check_access('write')

    def _expect(self, states, hint):
        for rec in self:
            if rec.state not in states:
                raise UserError(self.env._('Discovery %(n)s berstatus "%(s)s". %(h)s', n=rec.display_name,
                                           s=dict(STATES)[rec.state], h=hint))

    def action_start_search(self):
        self._require_purchasing()
        self._expect(('new',), self.env._('Mulai pencarian hanya untuk discovery Baru.'))
        for rec in self:
            internal(rec).write({'state': 'searching', 'owner_id': rec.owner_id.id or self.env.uid})
            if rec.task_id:
                rec.task_id.sudo().write({'user_ids': [(4, rec.owner_id.id or self.env.uid)]})
        return True

    def action_new_candidate(self):
        """Halaman produk baru berstatus Kandidat, namanya dari “Yang Dicari”. Setelah disimpan, produknya masuk ke daftar kandidat permintaan ini."""
        self.ensure_one()
        self._require_purchasing()
        self._expect(OPEN, self.env._('Kandidat hanya ditambahkan selama pencariannya berjalan.'))
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kandidat Baru'), 'res_model': 'product.template', 'view_mode': 'form', 'views': [(False, 'form')],
                'context': {'default_pi_state': 'candidate', 'default_name': self._first_line(self.requirement_summary)[:100], 'pi_discovery_id': self.id}}

    def action_candidates_found(self):
        self._require_purchasing()
        self._expect(('new', 'searching'), self.env._('Kandidat dicatat saat pencarian.'))
        for rec in self:
            if not rec.option_ids:
                raise UserError(self.env._('Tambahkan minimal satu kandidat di tab "Kandidat & Perbandingan", lalu klik "Kandidat Ditemukan".'))
            internal(rec).write({'state': 'candidates_found'})
        return True

    def action_start_verification(self):
        """Verifikasi teknis untuk semua kandidat berstatus Dipertimbangkan/Terpilih (satu verifikasi menunggu per produk)."""
        self._require_purchasing()
        self._expect(('candidates_found', 'verifying'), self.env._('Tandai "Kandidat Ditemukan" dulu.'))
        for rec in self:
            options = rec.option_ids.filtered(lambda o: o.decision != 'rejected')
            if not options:
                raise UserError(self.env._('Semua kandidat sudah ditolak. Tambahkan kandidat lain atau klik "Tidak Bisa Dipenuhi".'))
            for option in options:
                option.action_request_technical()
            internal(rec).write({'state': 'verifying'})
        return True

    def action_resolve(self):
        self._require_purchasing()
        self._expect(('candidates_found', 'verifying'), self.env._('Selesaikan setelah kandidat dipilih.'))
        Verification = self.env['pi.verification'].sudo()
        for rec in self:
            option = rec.selected_option_id
            if not option:
                raise UserError(self.env._('Tandai satu kandidat sebagai "Terpilih" di tab perbandingan, lalu klik "Selesaikan".'))
            if rec.resolution not in ('found', 'alternative'):
                raise UserError(self.env._('Isi "Hasil" (ditemukan atau alternatif), lalu klik "Selesaikan".'))
            latest = Verification.search([('product_tmpl_id', '=', option.product_tmpl_id.id), ('kind', '=', 'technical'),
                                          ('result', '!=', 'pending')], order='verified_at desc, id desc', limit=1)
            if not latest or latest.result == 'failed':
                raise UserError(self.env._('Produk %s belum lulus verifikasi teknis. Klik "Minta Verifikasi Teknis" pada kandidat dan tunggu keputusan Verifikator Teknis.',
                                           option.product_tmpl_id.display_name))
            rec._close('resolved', {'selected_product_id': option.product_tmpl_id.id})
        return True

    def action_cannot_fulfill(self):
        self._require_purchasing()
        self._expect(OPEN, self.env._('Sudah ditutup.'))
        for rec in self:
            if not (rec.resolution_note or '').strip():
                raise UserError(self.env._('Isi "Catatan Hasil" (mengapa tidak bisa dipenuhi), lalu klik "Tidak Bisa Dipenuhi".'))
            rec._close('cannot_fulfill', {'resolution': 'none'})
        return True

    def action_cancel(self):
        self._require_purchasing()
        self._expect(OPEN, self.env._('Sudah ditutup.'))
        for rec in self:
            if not (rec.resolution_note or '').strip():
                raise UserError(self.env._('Isi "Catatan Hasil" (alasan pembatalan), lalu klik "Batalkan".'))
            rec._close('cancelled', {})
        return True

    def _close(self, state, extra):
        self.ensure_one()
        internal(self).write({'state': state, 'resolved_at': self.env.cr.now(), **extra})
        for task in (self.task_id | self.origin_ids.task_id).sudo():
            if task.state not in ('1_done', '1_canceled'):
                task.write({'state': '1_canceled' if state == 'cancelled' else '1_done'})
        self.env['pi.decision']._log('discovery', self, state, self.env._('Discovery %s: %s', self.display_name, dict(STATES)[state]),
                                     reason=self.resolution_note)
        self.env['clickerp.domain.event']._emit(
            'pi.discovery.resolved', self,
            {'state': state, 'resolution': self.resolution, 'product_tmpl_id': self.selected_product_id.id,
             'origins': [{'model': o.res_model, 'id': o.res_id} for o in self.origin_ids], 'note': self.resolution_note or ''},
            key=f'pi.discovery.resolved:{self.id}')

    def action_open_origins(self):
        self.ensure_one()
        origin = self.origin_ids[:1]
        if not origin:
            raise UserError(self.env._('Discovery ini dibuat langsung oleh Purchasing; tidak ada inquiry asal.'))
        return {'type': 'ir.actions.act_window', 'res_model': origin.res_model, 'res_id': origin.res_id, 'view_mode': 'form'}

    # ------------------------------------------------------------------ penerima peristiwa dari Inquiry (Fase 2)
    @on_event('pi.discovery.requested')
    def _handle_requested(self, event, payload):
        """Inquiry meminta discovery: gabungkan ke permintaan terbuka yang sama (bila ada), atau buat baru. Idempoten."""
        Origin = self.env['pi.discovery.origin'].sudo()
        origin_model, origin_id = payload.get('origin_model'), payload.get('origin_id')
        if origin_model and Origin.search_count([('res_model', '=', origin_model), ('res_id', '=', origin_id)]):
            return
        details = [l for l in (payload.get('summary') or '').splitlines() if l.strip() and not l.startswith('Diminta:')]
        text = '\n'.join([payload.get('name') or ''] + details).strip()
        key = normalize_key(payload.get('name'))
        company_id = event.company_id.id or self.env.company.id
        deadline = fields.Date.to_date(payload['deadline']) if payload.get('deadline') else False
        due = deadline - timedelta(days=3) if deadline else False
        record = self.sudo().search([('normalized_key', '=', key), ('state', 'in', OPEN), ('company_id', '=', company_id)], limit=1) if key else self.browse()
        if record:
            if due and (not record.due_date or due < record.due_date):
                record.due_date = due
            if payload.get('priority') == '1':
                record.priority = '1'
        else:
            record = self.sudo().create({'requirement_summary': text, 'due_date': due, 'priority': payload.get('priority') or '0',
                                         'company_id': company_id, 'task_id': payload.get('task_id') or False})
        Origin.create({'discovery_id': record.id, 'res_model': origin_model, 'res_id': origin_id, 'label': payload.get('name') or text[:80],
                       'task_id': payload.get('task_id') or False})
        origin = self.env[origin_model].sudo().browse(origin_id).exists() if origin_model in self.env else None
        if origin and hasattr(origin, '_pi_source_record'):   # lampiran permintaan ikut, tanpa dependensi ke modul asal
            self.env['clickerp.smartfill.service'].sudo().copy_attachments(origin._pi_source_record(), record.sudo())
        record.message_post(body=self.env._('Permintaan baru dari %s: %s', origin_model or '-', payload.get('name') or ''))

    # ------------------------------------------------------------------ keterlambatan
    @api.model
    def _overdue_domain(self):
        return [('state', 'in', OPEN), ('due_date', '<', fields.Date.context_today(self))]


class DiscoveryOrigin(models.Model):
    _name = 'pi.discovery.origin'
    _description = 'Asal Permintaan Discovery'
    _order = 'id'

    discovery_id = fields.Many2one('pi.discovery.request', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='discovery_id.company_id', store=True)
    res_model = fields.Char('Model', required=True)
    res_id = fields.Many2oneReference('Rekaman', model_field='res_model', required=True)
    label = fields.Char('Permintaan')
    task_id = fields.Many2one('project.task', 'Tugas', ondelete='set null')

    _origin_unique = models.Constraint('unique(res_model, res_id)', 'Permintaan ini sudah tercatat pada sebuah discovery.')

    def action_open(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': self.res_model, 'res_id': self.res_id, 'view_mode': 'form'}


class DiscoveryOption(models.Model):
    _name = 'pi.discovery.option'
    _description = 'Kandidat Discovery'
    _order = 'discovery_id, decision desc, landed_per_unit, id'

    discovery_id = fields.Many2one('pi.discovery.request', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='discovery_id.company_id', store=True)
    discovery_state = fields.Selection(related='discovery_id.state', string='Status Discovery')
    product_tmpl_id = fields.Many2one('product.template', 'Produk Kandidat', required=True, ondelete='restrict',
                                      help='Produk yang dibuat sebagai Kandidat (belum bisa dijual/dibeli sampai lulus tinjauan).')
    quotation_line_id = fields.Many2one('pi.supplier.quotation.line', 'Kutipan', domain="[('product_tmpl_id', '=', product_tmpl_id)]", ondelete='set null')
    cost_analysis_id = fields.Many2one('pi.cost.analysis', 'Analisis Biaya', domain="[('quotation_line_id', '=', quotation_line_id)]", ondelete='set null')
    partner_id = fields.Many2one(related='quotation_line_id.partner_id', string='Pemasok')
    supplier_state = fields.Char('Status Pemasok', compute='_compute_supplier')
    supplier_otd_pct = fields.Float('Tepat Waktu %', compute='_compute_supplier', aggregator='avg')
    currency_id = fields.Many2one(related='quotation_line_id.currency_id', string='Mata Uang')
    unit_price = fields.Monetary('Harga Beli / Unit', related='quotation_line_id.unit_price', currency_field='currency_id')
    company_currency_id = fields.Many2one(related='company_id.currency_id')
    landed_per_unit = fields.Monetary('Biaya Mendarat / Unit', related='cost_analysis_id.landed_per_unit', currency_field='company_currency_id', store=True)
    moq = fields.Float('MOQ', related='quotation_line_id.moq')
    lead_time_days = fields.Integer('Lead Time (hari)', related='quotation_line_id.lead_time_days')
    warranty_months = fields.Integer('Garansi (bulan)', related='quotation_line_id.warranty_months')
    quotation_valid_until = fields.Datetime('Kutipan Berakhir', related='quotation_line_id.quotation_id.valid_until')
    technical_result = fields.Char('Verifikasi Teknis', compute='_compute_technical')
    spec_note = fields.Text('Kecocokan Spesifikasi', help='Bandingkan persyaratan permintaan dengan datasheet kandidat: apa yang terpenuhi dan apa yang belum.')
    decision = fields.Selection([('considering', 'Dipertimbangkan'), ('shortlisted', 'Daftar Pendek'), ('selected', 'Terpilih'), ('rejected', 'Ditolak')],
                                'Keputusan', default='considering', required=True)
    reject_reason = fields.Char('Alasan Ditolak')
    best_price = fields.Boolean('Termurah', compute='_compute_best')
    best_lead = fields.Boolean('Tercepat', compute='_compute_best')
    best_warranty = fields.Boolean('Garansi Terlama', compute='_compute_best')

    @api.depends('partner_id')
    def _compute_supplier(self):
        for rec in self:
            profile = self.env['pi.supplier.profile'].sudo().search([('partner_id', '=', rec.partner_id.id), ('company_id', '=', rec.company_id.id)], limit=1) \
                if rec.partner_id else False
            rec.supplier_state = dict(profile._fields['state'].selection)[profile.state] if profile else self.env._('Belum punya profil')
            rec.supplier_otd_pct = profile.perf_otd_pct if profile else 0.0

    @api.depends('product_tmpl_id')
    def _compute_technical(self):
        labels = dict(self.env['pi.verification']._fields['result'].selection)
        for rec in self:
            latest = self.env['pi.verification'].sudo().search([('product_tmpl_id', '=', rec.product_tmpl_id.id), ('kind', '=', 'technical')],
                                                               order='id desc', limit=1)
            rec.technical_result = labels[latest.result] if latest else self.env._('Belum diminta')

    @api.depends('discovery_id.option_ids.landed_per_unit', 'discovery_id.option_ids.lead_time_days', 'discovery_id.option_ids.warranty_months',
                 'discovery_id.option_ids.decision')
    def _compute_best(self):
        for rec in self:
            peers = rec.discovery_id.option_ids.filtered(lambda o: o.decision != 'rejected')
            costs = [o.landed_per_unit for o in peers if o.landed_per_unit]
            leads = [o.lead_time_days for o in peers if o.lead_time_days]
            warranties = [o.warranty_months for o in peers if o.warranty_months]
            live = rec.decision != 'rejected'
            rec.best_price = bool(live and rec.landed_per_unit and costs and rec.landed_per_unit == min(costs))
            rec.best_lead = bool(live and rec.lead_time_days and leads and rec.lead_time_days == min(leads))
            rec.best_warranty = bool(live and rec.warranty_months and warranties and rec.warranty_months == max(warranties))

    @api.constrains('decision', 'discovery_id')
    def _check_single_selected(self):
        for rec in self:
            if rec.decision == 'selected' and len(rec.discovery_id.option_ids.filtered(lambda o: o.decision == 'selected')) > 1:
                raise ValidationError(self.env._('Hanya satu kandidat yang boleh "Terpilih". Ubah pilihan sebelumnya dulu.'))

    @api.constrains('decision', 'reject_reason')
    def _check_reject_reason(self):
        for rec in self:
            if rec.decision == 'rejected' and not (rec.reject_reason or '').strip():
                raise ValidationError(self.env._('Isi "Alasan Ditolak" supaya orang lain tahu mengapa kandidat ini gugur.'))

    @api.constrains('quotation_line_id', 'product_tmpl_id')
    def _check_line_matches_product(self):
        for rec in self:
            if rec.quotation_line_id and rec.quotation_line_id.product_tmpl_id != rec.product_tmpl_id:
                raise ValidationError(self.env._('Kutipan yang dipilih bukan untuk produk kandidat ini.'))

    def _check_open(self, discoveries):
        if not is_internal(self.env) and discoveries.filtered(lambda d: d.state not in OPEN):
            raise UserError(self.env._('Discovery ini sudah ditutup; kandidatnya tidak dapat diubah.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_open(self.env['pi.discovery.request'].browse([v['discovery_id'] for v in vals_list if v.get('discovery_id')]))
        return super().create(vals_list)

    def write(self, vals):
        self._check_open(self.discovery_id)
        return super().write(vals)

    def unlink(self):
        self._check_open(self.discovery_id)
        return super().unlink()

    def action_request_technical(self):
        """Verifikasi teknis atas produk kandidat (satu verifikasi menunggu per produk)."""
        for rec in self:
            rec.product_tmpl_id.action_pi_request_verification()
        return True

    def action_create_quotation(self):
        """Kandidat → Kutipan Pemasok: produk dan uraian terbawa; Anda tinggal memilih pemasok dan harga (atau tempel teksnya)."""
        self.ensure_one()
        if not self.env.user.has_group(PURCHASING):
            raise AccessError(self.env._('Hanya peran Purchasing yang dapat mencatat kutipan.'))
        action = {'type': 'ir.actions.act_window', 'res_model': 'pi.supplier.quotation', 'view_mode': 'form', 'views': [(False, 'form')]}
        if self.quotation_line_id:
            return dict(action, res_id=self.quotation_line_id.quotation_id.id, context={})
        discovery = self.discovery_id
        return dict(action, name=self.env._('Kutipan untuk %s', self.product_tmpl_id.display_name), context={
            'pi_discovery_option_id': self.id, 'default_notes': discovery.requirement_summary,
            'default_line_ids': [(0, 0, {'product_tmpl_id': self.product_tmpl_id.id, 'min_qty': 1.0,
                                         'description_supplier': discovery._first_line(discovery.requirement_summary)[:200]})]})

    def action_select(self):
        for rec in self:
            others = rec.discovery_id.option_ids - rec
            others.filtered(lambda o: o.decision == 'selected').write({'decision': 'shortlisted'})
            rec.write({'decision': 'selected', 'reject_reason': False})
        return True


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    @api.model_create_multi
    def create(self, vals_list):
        """Kandidat yang dibuat dari satu permintaan pencarian langsung menjadi pilihannya."""
        products = super().create(vals_list)
        discovery_id = self.env.context.get('pi_discovery_id')
        discovery = self.env['pi.discovery.request'].browse(discovery_id).exists() if isinstance(discovery_id, int) else None
        if discovery and discovery.state in OPEN and discovery.has_access('write'):
            self.env['pi.discovery.option'].with_context(pi_discovery_id=False).create(
                [{'discovery_id': discovery.id, 'product_tmpl_id': product.id} for product in products if product.pi_state == 'candidate'])
        return products
