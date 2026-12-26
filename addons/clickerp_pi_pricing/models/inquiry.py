"""Harga pada baris Inquiry: dihitung otomatis saat disimpan, tidak pernah menggagalkan simpan draf, tidak menimpa harga manual."""
import json
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal
from odoo.addons.clickerp_pi_inquiry.models.line import InquiryLine as BaseLine

from ..lib.calculator import D
from .override import APPROVER
from .recommendation import PRICE_SOURCES, PRICING_STATUS

_logger = logging.getLogger(__name__)

SALES = 'clickerp_pi_core.group_pi_sales'
VIEWERS = 'clickerp_pi_core.group_pi_sales,clickerp_pi_core.group_pi_cost'
CLOSED = ('won', 'lost', 'cancelled')
LINE_TRIGGERS = {'product_tmpl_id', 'qty', 'uom_id', 'pricing_addon_ids', 'selected_unit_price', 'inquiry_id'}
INQUIRY_TRIGGERS = {'partner_id', 'payment_term_id', 'priority', 'company_id'}
PRICE_FIELDS = {'selected_unit_price', 'pricing_addon_ids'}
FIXED_SOURCES = ('manual', 'approved')   # harga yang tidak pernah diubah oleh hitung ulang
OUTCOME = {'won': 'won', 'lost': 'lost', 'cancelled': 'cancelled'}


class Inquiry(models.Model):
    _inherit = 'pi.inquiry'

    payment_term_id = fields.Many2one('account.payment.term', 'Termin Pembayaran', compute='_compute_payment_term_id', store=True, readonly=False,
                                      precompute=True, help='Terisi dari pelanggan. Termin lebih panjang menaikkan biaya modal dan harga.')
    pricing_blocked_count = fields.Integer('Baris Harga Bermasalah', compute='_compute_pricing_blocked_count', compute_sudo=True,
                                           search='_search_pricing_blocked_count')

    @api.depends('partner_id', 'company_id')
    def _compute_payment_term_id(self):
        for rec in self:
            term = rec.partner_id.with_company(rec.company_id).property_payment_term_id
            rec.payment_term_id = term or rec.payment_term_id

    @api.depends('line_ids.pricing_status', 'line_ids.sale_line_id', 'line_ids.match_status')
    def _compute_pricing_blocked_count(self):
        for rec in self:
            rec.pricing_blocked_count = len(rec.line_ids.filtered(
                lambda l: not l.sale_line_id and l.pricing_status == 'below_floor_pending_approval'))

    def _search_pricing_blocked_count(self, operator, value):
        if operator != '>' or value != 0:
            return NotImplemented
        return [('line_ids', 'any', [('sale_line_id', '=', False), ('pricing_status', '=', 'below_floor_pending_approval')])]

    def write(self, vals):
        res = super().write(vals)
        if INQUIRY_TRIGGERS & set(vals) and not is_internal(self.env):
            self.line_ids._pricing_autorun()
        return res

    def _set_state(self, state):
        res = super()._set_state(state)
        for rec in self:
            rec.sudo().line_ids.latest_recommendation_id._follow_up({'outcome_status': OUTCOME.get(state, 'open')})
        return res

    def action_pricing_recalculate(self):
        self.check_access('write')
        self.line_ids._pricing_run()
        return True


class InquiryLine(models.Model):
    _inherit = 'pi.inquiry.line'

    SYSTEM_FIELDS = BaseLine.SYSTEM_FIELDS + ('price_source', 'pricing_status', 'pricing_note', 'latest_recommendation_id', 'requires_reconfirm_cost',
                                              'price_override_id')
    _zf_ui_tier = {**BaseLine._zf_ui_tier, 'selected_unit_price': 'primary', 'pricing_addon_ids': 'secondary'}
    _zf_derived = {**BaseLine._zf_derived, 'selected_unit_price': 'mesin harga (harga Rekomendasi)'}

    pricing_currency_id = fields.Many2one(related='company_id.currency_id', string='Mata Uang Harga')
    selected_unit_price = fields.Monetary('Harga / Satuan', currency_field='pricing_currency_id', copy=False, groups=VIEWERS,
                                          help='DPP, sebelum PPN. Kosong = memakai harga Rekomendasi. Harga yang Anda ketik tidak pernah ditimpa '
                                               'hitung ulang; kosongkan untuk kembali ke harga otomatis.')
    price_choice = fields.Char('Pilihan Jangkar', store=False, groups=VIEWERS,
                               help='Teknis: "jenis:harga" yang dipilih di panel sebelum disimpan. Tidak berlaku bila harganya lalu diketik ulang.')
    price_source = fields.Selection(PRICE_SOURCES, 'Sumber Harga', readonly=True, copy=False, groups=VIEWERS)
    latest_recommendation_id = fields.Many2one('pi.price.recommendation', 'Perhitungan Terakhir', readonly=True, copy=False, ondelete='set null',
                                               groups=VIEWERS)
    pricing_status = fields.Selection(PRICING_STATUS, 'Status Harga', readonly=True, copy=False, index=True, groups=VIEWERS)
    pricing_note = fields.Char('Catatan Harga', readonly=True, copy=False, groups=VIEWERS)
    requires_reconfirm_cost = fields.Boolean('Biaya Perlu Dikonfirmasi', readonly=True, copy=False, groups=VIEWERS)
    price_override_id = fields.Many2one('pi.price.override', 'Override Harga', readonly=True, copy=False, ondelete='set null', groups=VIEWERS)
    pricing_addon_ids = fields.Many2many('pi.pricing.rule', 'pi_inquiry_line_pricing_addon_rel', 'line_id', 'rule_id', 'Tambahan', copy=True,
                                         domain=[('trigger', '=', 'addon')], groups=VIEWERS, help='Mis. kalibrasi atau instalasi. Biayanya ikut dihitung.')

    # ------------------------------------------------------------------ simpan → hitung
    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [dict(vals) for vals in vals_list]
        choices = [vals.pop('price_choice', None) for vals in vals_list]
        for vals in vals_list:
            if not vals.get('selected_unit_price'):
                vals.pop('selected_unit_price', None)
        self._check_price_rights(vals_list)
        lines = super().create(vals_list)
        for line, vals, choice in zip(lines, vals_list, choices):
            if vals.get('selected_unit_price') and not is_internal(self.env):
                line._pricing_store({'price_source': line._pricing_chosen_source(vals['selected_unit_price'], choice)})
        lines._pricing_autorun()
        return lines

    def write(self, vals):
        if is_internal(self.env):
            return super().write(vals)
        vals = dict(vals)
        choice = vals.pop('price_choice', None)
        self._check_price_rights([vals])
        res = super().write(vals)
        if 'selected_unit_price' in vals:
            self._pricing_store({'price_source': self._pricing_chosen_source(vals['selected_unit_price'], choice)})
        if LINE_TRIGGERS & set(vals):
            self._pricing_autorun()
        return res

    @api.model
    def _pricing_chosen_source(self, price, choice):
        """Sumber harga yang disimpan lewat formulir: jangkar pilihan panel bila harganya tidak diketik ulang, selain itu manual."""
        if not price:
            return False
        kind, _sep, chosen = (choice or '').partition(':')
        try:
            same = D(chosen) == D(price)
        except ArithmeticError:
            same = False
        return kind if same and kind in ('floor', 'recommended', 'list') else 'manual'

    def _check_price_rights(self, vals_list):
        if any(PRICE_FIELDS & set(v) for v in vals_list) and not (self.env.su or self.env.user.has_group(SALES)):
            raise AccessError(self.env._('Harga jual pada Inquiry hanya dapat diubah oleh peran Penjualan & Pemasaran.'))

    @api.constrains('selected_unit_price')
    def _check_selected_price(self):
        for rec in self.sudo():
            if rec.selected_unit_price < 0:
                raise UserError(self.env._('Harga tidak boleh negatif. Kosongkan untuk memakai harga Rekomendasi.'))

    @api.onchange('selected_unit_price')
    def _onchange_selected_unit_price(self):
        for rec in self:
            if rec.selected_unit_price != rec._origin.selected_unit_price:
                rec.price_source = self._pricing_chosen_source(rec.selected_unit_price, rec.price_choice)

    def _pricing_store(self, vals):
        """Tulisan sistem: melewati kait simpan dan tidak menghapus tanda isian otomatis."""
        if vals:
            internal(self.sudo()).with_context(zf_auto=True).write(vals)

    def _pricing_autorun(self):
        """Hitung setelah simpan. Kegagalan tidak membatalkan simpan draf, tetapi terlihat pada status dan tercatat di log server."""
        for line in self:
            try:
                with self.env.cr.savepoint():
                    line._pricing_run()
            except Exception:  # noqa: BLE001
                _logger.exception('Perhitungan harga baris inquiry %s gagal', line.id)
                line._pricing_store({'pricing_status': 'config_error', 'pricing_note': self.env._(
                    'Harga gagal dihitung. Buka Rincian Harga untuk mencoba lagi, atau hubungi Administrator.')})

    # ------------------------------------------------------------------ hitung ulang
    def _pricing_context(self, qty=None):
        self.ensure_one()
        line = self.sudo()
        inquiry = line.inquiry_id
        return self.env['pi.pricing.service']._context(
            line.product_tmpl_id, line.qty if qty is None else qty, line.uom_id, line.company_id or self.env.company,
            partner=inquiry.partner_id or inquiry.lead_id.partner_id, payment_term=inquiry.payment_term_id, priority=inquiry.priority, inquiry=inquiry,
            addons=line.pricing_addon_ids)

    def _pricing_run(self):
        """Hitung, simpan log bila hasilnya berubah, perbarui harga otomatis dan status. Harga manual tidak disentuh."""
        Service = self.env['pi.pricing.service']
        Log = internal(self.env['pi.price.recommendation'].sudo())
        for line in self.filtered(lambda l: not l.sale_line_id):
            rec, ctx = line.sudo(), line._pricing_context()
            res = Service._calculate(ctx)
            log = rec.latest_recommendation_id
            if res['status'] == 'none':
                log = log.browse()
            else:
                vals = Service._log_values(res, ctx, rec)
                if log.fingerprint != vals['fingerprint']:
                    log = Log.create(vals)
            price, source, old = D(rec.selected_unit_price), rec.price_source, rec.selected_unit_price
            meta = rec._zf_meta()
            meta.pop('selected_unit_price', None)   # harga pilihan pengguna tidak ditandai otomatis
            if source not in FIXED_SOURCES:
                kind = source if source in ('floor', 'list') else 'recommended'
                price = Service._anchor_price(res, kind)
                source = kind if price else False
                if price:
                    meta['selected_unit_price'] = {'source': 'rule', 'confidence': res['confidence']}
            override = rec.price_override_id._sync(res, price, ctx)
            line._pricing_store({
                'selected_unit_price': float(price), 'price_source': source, 'latest_recommendation_id': log.id, 'price_override_id': override.id,
                'pricing_status': Service._status_for(res, price, override.state == 'approved'), 'pricing_note': res['message'],
                'requires_reconfirm_cost': res['requires_reconfirm_cost'],
                'zf_meta': json.dumps(meta, ensure_ascii=False) if meta else False})
            log._follow_up({'selected_price': float(price), 'selected_source': source})
            if old and price and rec.price_source in ('floor', 'list') and rec.pricing_currency_id.compare_amounts(old, float(price)):
                rec.inquiry_id.message_post(body=self.env._(
                    'Harga "%(l)s" mengikuti perhitungan terbaru: %(a)s menjadi %(b)s.', l=rec.name, a=rec._pricing_money(old), b=rec._pricing_money(price)))

    def _pricing_money(self, value):
        return formatLang(self.env, float(value), currency_obj=self.sudo().pricing_currency_id)

    def _pricing_open(self):
        for line in self:
            line.check_access('write')
            if line.sale_line_id or line.inquiry_id.state in CLOSED:
                raise UserError(self.env._('Baris "%s" sudah masuk penawaran atau inquiry-nya sudah ditutup, jadi harganya tidak dapat diubah di sini.', line.name))

    # ------------------------------------------------------------------ tindakan (RPC dari panel harga)
    def pricing_panel(self):
        """Rincian harga terkini tanpa menyimpan apa pun."""
        self.ensure_one()
        self.check_access('read')
        Service = self.env['pi.pricing.service']
        Service._require_access()
        ctx = self._pricing_context()
        res, rec = Service._calculate(ctx), self.sudo()
        override = rec.price_override_id
        price = D(rec.selected_unit_price)
        data = Service._public(res, ctx, price=price, source=rec.price_source or None, override_ok=override._covers(res, price, ctx))
        editable = not rec.sale_line_id and rec.inquiry_id.state not in CLOSED and self.env.user.has_group(SALES) and self.has_access('write')
        superior = self.env['pi.price.override']._approval_superior(self.env.user, ctx['company'])
        data['superior'] = superior.name or False
        data['can_self_approve'] = self.env.user.has_group(APPROVER) and not superior
        data.update(line_id=self.id, name=rec.name, product=ctx['product'].name or '', editable=editable, override=override._panel_data())
        return data

    def action_recalculate_price(self):
        self._pricing_open()
        self._pricing_run()
        return self.pricing_panel() if len(self) == 1 else True

    def apply_price(self, kind, price=None):
        """kind: floor | recommended | list | manual | approved."""
        self.ensure_one()
        self._pricing_open()
        self._check_price_rights([{'selected_unit_price': price}])
        Service = self.env['pi.pricing.service']
        ctx = self._pricing_context()
        res = Service._calculate(ctx)
        if kind == 'manual':
            value = D(price)
        elif kind == 'approved':
            value = res['approved_price']
        elif kind in ('floor', 'recommended', 'list'):
            value = Service._anchor_price(res, kind)
        else:
            raise UserError(self.env._('Pilihan harga tidak dikenal.'))
        if value <= 0:
            raise UserError(res['message'] or self.env._('Harga ini belum tersedia. Isi harga lebih dari nol.'))
        self._pricing_store({'selected_unit_price': float(value), 'price_source': kind})
        self._pricing_run()
        return self.pricing_panel()

    def request_price_override(self, values):
        """values: reason_code, reason_note, competitor_ref, price (opsional; bila diisi menjadi harga manual), dan approve (Penyetuju Diskon
        mengajukan sekaligus memutuskan)."""
        self.ensure_one()
        self._pricing_open()
        if values.get('price'):
            self.apply_price('manual', values['price'])
        else:
            self._pricing_run()
        rec = self.sudo()
        if rec.pricing_status != 'below_floor_pending_approval':
            raise UserError(self.env._('Harga baris ini tidak memerlukan persetujuan.'))
        self._check_price_rights([{'selected_unit_price': 1}])
        self.env['pi.price.override']._request(self, values)
        return self.pricing_panel()

    def request_cost_reconfirm(self):
        """Satu klik ke Purchasing: tugas revalidasi biaya (satu tugas terbuka per produk) atau Discovery bila produknya belum ada."""
        self.ensure_one()
        self.check_access('read')
        self.env['pi.pricing.service']._require_access()
        rec = self.sudo()
        if not rec.product_tmpl_id:
            self.action_request_discovery()
            return self.pricing_panel()
        res = self.env['pi.pricing.service']._calculate(self._pricing_context())
        if res['status'] == 'ok' and res['confidence'] == 'high':
            raise UserError(self.env._('Biaya produk ini masih segar, jadi tidak perlu dikonfirmasi ulang.'))
        sourcing = res['status'] == 'pending_sourcing'
        reason = self.env._('Biaya belum ada.') if sourcing else ' '.join(self.env['pi.pricing.service']._reason_texts(res))
        task = self.env['pi.commercial.service'].request_revalidation(
            self.product_tmpl_id, self.env._('Diminta dari %(i)s, "%(l)s". %(r)s', i=rec.inquiry_id.name, l=rec.name, r=reason),
            code='pi.pricing.sourcing' if sourcing else 'pi.pricing.reconfirm', priority='1' if rec.inquiry_id.priority != '0' else '0').sudo()
        if not task.user_ids:
            task.user_ids = self.env.ref('clickerp_pi_core.group_pi_purchasing').sudo().user_ids.filtered(
                lambda u: u.active and not u.share and rec.company_id in u.company_ids)
        rec.inquiry_id.message_post(body=self.env._('Purchasing diminta %(a)s untuk "%(l)s" (tugas: %(t)s).', l=rec.name, t=task.name,
                                                    a=self.env._('mencari biaya') if sourcing else self.env._('mengonfirmasi ulang biaya')))
        return dict(self.pricing_panel(), notice=self.env._('Tugas untuk Purchasing sudah dibuat: %s', task.name))

    # ------------------------------------------------------------------ gerbang konversi
    def _pricing_blockers(self, quantities=None):
        """Alasan baris belum boleh menjadi penawaran. Selalu dihitung ulang supaya biaya basi atau persetujuan batal ikut terjaring."""
        problems = []
        Service = self.env['pi.pricing.service']
        self._pricing_run()
        for line in self:
            rec = line.sudo()
            qty = (quantities or {}).get(line.id, rec.qty)
            status, floor = rec.pricing_status, None
            if qty != rec.qty:   # jumlah pada wizard berbeda dari inquiry: periksa pada jumlah yang akan ditawarkan
                ctx = line._pricing_context(qty)
                res = Service._calculate(ctx)
                price = D(rec.selected_unit_price)
                status = Service._status_for(res, price, rec.price_override_id._covers(res, price, ctx))
                floor = res['floor_price']
            if status == 'below_floor_pending_approval':
                text = self.env._('harga %(p)s di bawah batas %(f)s dan belum disetujui. Naikkan harga atau klik "Ajukan Override Approval".',
                                  p=line._pricing_money(rec.selected_unit_price),
                                  f=line._pricing_money(floor or rec.latest_recommendation_id.floor_price))
            elif status in ('pending_sourcing', 'config_error') and not (rec.selected_unit_price > 0 and rec.price_source in FIXED_SOURCES):
                text = (rec.pricing_note or self.env._('biaya belum ada.')) + ' ' + self.env._('Atau isi harga sendiri di Rincian Harga.')
            else:
                continue
            problems.append({'line_id': line.id, 'name': rec.name, 'status': status, 'message': text})
        return problems

