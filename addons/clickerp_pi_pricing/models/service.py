"""Layanan harga: mengumpulkan data Odoo → lib/calculator.py → payload untuk layar. Tanpa AI, tanpa menulis apa pun kecuali diminta baris.

Perhitungan membaca biaya sebagai sudo; payload disaring menurut hak pengguna di `_public` (satu-satunya pintu keluar ke klien)."""
import hashlib
import json
import logging
from datetime import timedelta
from decimal import Decimal

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.misc import format_date, formatLang

from odoo.addons.clickerp_pi_core.models.events import on_event
from odoo.addons.clickerp_pi_core.models.util import pi_timezone, utc_to_local

from ..lib import calculator as calc
from ..lib.calculator import D, ONE, ZERO, pct

_logger = logging.getLogger(__name__)

COST = 'clickerp_pi_core.group_pi_cost'
SALES = 'clickerp_pi_core.group_pi_sales'
MAX_BATCH = 200
SOURCE_LABELS = {
    'sourcing_quote': 'Kutipan pemasok', 'manual': 'Isian Finance', 'offer_version': 'Versi penawaran', 'stock_fifo': 'Stok (FIFO)',
    'stock_avg': 'Stok (rata-rata)', 'supplier_info': 'Harga beli pemasok', 'standard_price': 'Biaya pada produk'}
REASONS = {
    'aging': 'Biaya mulai menua ({age} hari).', 'stale': 'Biaya sudah usang ({age} hari).', 'expired': 'Masa berlaku biaya sudah berakhir.',
    'fx_spike': 'Kurs bergeser melewati batas sejak biaya dicatat.', 'basis_changed': 'Dasar biaya berubah sejak dianalisis.',
    'not_landed': 'Biaya belum memuat ongkos kirim, bea, dan biaya lain.', 'unknown_date': 'Tanggal biaya tidak diketahui.',
    'no_rate': 'Kurs mata uang biaya hari ini belum ada di tabel kurs.', 'fresh': 'Biaya masih segar ({age} hari).'}
ANCHORS = (('floor', 'Lantai'), ('recommended', 'Rekomendasi'), ('list', 'Daftar'))


class PricingService(models.AbstractModel):
    _name = 'pi.pricing.service'
    _description = 'Layanan Mesin Harga'

    # ------------------------------------------------------------------ API publik (RPC)
    @api.model
    def preview(self, payloads):
        """Hitung banyak baris tanpa menyimpan apa pun. Urutan hasil = urutan masukan."""
        self._require_access()
        if len(payloads or []) > MAX_BATCH:
            raise AccessError(self.env._('Terlalu banyak baris sekaligus (maksimal %s).', MAX_BATCH))
        out = []
        for payload in payloads or []:
            ctx = self._context_from_payload(payload)
            res, price = self._calculate(ctx), D(payload.get('selected_price'))
            line = self.env['pi.inquiry.line'].browse(payload.get('line_id') or []).sudo()
            data = self._public(res, ctx, price=price, source=payload.get('price_source') or None,
                                override_ok=line.price_override_id._covers(res, price, ctx))
            out.append(dict(data, override=line.price_override_id._panel_data()))
        return out

    def _require_access(self):
        user = self.env.user
        if not (self.env.su or user.has_group(SALES) or user.has_group(COST)):
            raise AccessError(self.env._('Rincian harga hanya untuk Penjualan dan pengguna yang berhak melihat biaya.'))

    # ------------------------------------------------------------------ konteks perhitungan
    def _context_from_payload(self, payload):
        def record(model, key):
            value = payload.get(key)
            rec = self.env[model].browse(value).exists() if isinstance(value, int) and value > 0 else self.env[model]
            if rec:
                rec.check_access('read')
            return rec

        line = record('pi.inquiry.line', 'line_id')
        inquiry = record('pi.inquiry', 'inquiry_id') or line.inquiry_id
        base = {'partner': 'partner_id', 'payment_term': 'payment_term_id'}
        values = {k: record(inquiry._fields[f].comodel_name, f) if f in payload else inquiry[f] for k, f in base.items()}
        addons = payload.get('addon_ids')
        return self._context(
            record('product.template', 'product_tmpl_id'), payload.get('qty'), record('uom.uom', 'uom_id'), inquiry.company_id or self.env.company,
            partner=values['partner'], payment_term=values['payment_term'],
            priority=payload.get('priority') or inquiry.priority or '0', inquiry=inquiry,
            addons=self.env['pi.pricing.rule'].browse([i for i in addons if isinstance(i, int)]).exists() if addons is not None else line.pricing_addon_ids)

    @api.model
    def _context(self, product, qty, uom, company, partner=None, payment_term=None, priority='0', inquiry=None, addons=None):
        product = product.sudo().with_company(company)
        price_uom = uom if uom and product and uom._has_common_reference(product.uom_id) else product.uom_id
        qty = D(qty)
        qty = qty if qty > 0 else ONE
        factor = D(price_uom.factor) / D(product.uom_id.factor) if product and price_uom != product.uom_id else ONE
        ctx = {
            'product': product, 'qty': qty, 'uom': price_uom.sudo(), 'factor': factor, 'company': company.sudo(),
            'currency': company.sudo().currency_id, 'partner': (partner or self.env['res.partner']).sudo(),
            'payment_term': (payment_term or self.env['account.payment.term']).sudo(), 'priority': priority or '0',
            'inquiry': (inquiry or self.env['pi.inquiry']).sudo(), 'addons': (addons or self.env['pi.pricing.rule']).sudo(),
            'today': self._today(company)}
        ctx['top_days'] = self._top_days(ctx['payment_term'])
        ctx['stock_status'] = 'ready'
        if product and product.type != 'service':
            ctx['stock_status'] = 'ready' if D(product.with_context(sale_ready_only=True).qty_available) >= qty * factor else 'indent'
        return ctx

    @api.model
    def _top_days(self, term):
        """Hari terlama sampai lunas. Termin akhir bulan dihitung paling lama (aman untuk biaya modal)."""
        extra = {'days_after_end_of_month': 30, 'days_after_end_of_next_month': 60, 'days_end_of_month_on_the': 30}
        return max((line.nb_days + extra.get(line.delay_type, 0) for line in term.line_ids), default=0)

    # ------------------------------------------------------------------ kurs
    @api.model
    def _today(self, company):
        """Hari ini menurut zona perusahaan. JANGAN pakai `context_today` di mesin ini: bila zona pengguna kosong ia jatuh ke UTC,
        sehingga dini hari biaya bertanggal hari ini dianggap belum berlaku dan harga di bawah batas lolos."""
        return self._local_date(self.env.cr.now(), company.sudo())

    @api.model
    def _rate(self, currency, company, date):
        """Kurs ke mata uang perusahaan sebagai float; None bila tabel kurs belum punya data (bukan 1:1 karangan)."""
        target = company.currency_id
        if not currency or currency == target:
            return 1.0
        date = date or self._today(company)
        known = self.env['res.currency.rate'].sudo().search_count([
            ('currency_id', 'in', (currency.id, target.id)), ('name', '<=', date), ('company_id', 'in', (False, company.id, company.root_id.id))], limit=1)
        # Odoo memakai kurs SEBELUM tanggal yang diminta; +1 hari supaya kurs yang dicatat hari ini langsung menjaga lantai harga.
        return currency._get_conversion_rate(currency, target, company, date + timedelta(days=1)) if known else None

    # ------------------------------------------------------------------ HPP aktif
    def _local_date(self, value, company):
        return utc_to_local(value, pi_timezone(self.env, company)).date() if value else None

    def _candidate(self, source, base, record, date, expires=None, foreign=ZERO, currency=None, base_rate=None, company=None, ref=None, **extra):
        """`base` dan `foreign` per satuan produk dalam mata uang perusahaan pada kurs dasar. `foreign` = bagian yang terpapar kurs."""
        return {'source': source, 'base': D(base), 'foreign': D(foreign), 'currency': currency, 'base_rate': D(base_rate or 1), 'date': date,
                'expires': expires, 'model': record._name, 'id': record.id, 'ref': ref or record.display_name, 'buffer': None, 'cap': 'high',
                'flags': [], 'parts': {}, 'company': company, **extra}

    def _document_costs(self, product, company):
        """Dokumen biaya yang bertanggung jawab: Analisis Biaya disetujui Finance, lembar biaya, dan versi penawaran."""
        out = []
        analysis = self.env['pi.cost.analysis'].sudo().search(
            [('product_tmpl_id', '=', product.id), ('company_id', '=', company.id), ('state', '=', 'approved')], order='approved_at desc, id desc', limit=1)
        if analysis:
            data, qty, rate = analysis._breakdown(), D(analysis.qty or 1), D(analysis.fx_rate or 1)
            included = {c: D(v) for c, v in data['amounts'].items() if c.include_in_cost}
            foreign = ZERO
            if analysis.quote_currency_id != company.currency_id:
                local = sum((v for c, v in included.items() if c.basis in ('fixed', 'per_unit') and c.currency_id in (self.env['res.currency'], company.currency_id)), ZERO)
                foreign = D(data['landed']) - local
            parts = {'goods': D(data['goods']) / qty}
            for component, value in included.items():
                parts[component.kind] = parts.get(component.kind, ZERO) + value / qty
            out.append(self._candidate(
                'sourcing_quote', D(data['landed']) / qty, analysis, self._local_date(analysis.approved_at, company) or analysis.fx_date,
                expires=analysis.valid_until_date, foreign=foreign / qty, currency=analysis.quote_currency_id, base_rate=rate, company=company,
                flags=['basis_changed'] if analysis.basis_changed else [], parts=parts))
        sheet = self.env['pi.landed.cost.sheet'].sudo().search(
            [('product_tmpl_id', '=', product.id), ('company_id', '=', company.id), ('effective_date', '<=', self._today(company))], limit=1)
        if sheet:
            goods, local = sheet._parts()
            out.append(self._candidate(
                sheet.source, goods + local, sheet, sheet.effective_date, expires=sheet.expires_at, currency=sheet.currency_id,
                foreign=goods if sheet.currency_id != company.currency_id else ZERO, base_rate=sheet.base_fx_rate, company=company,
                buffer=pct(sheet.fx_buffer_pct), parts={
                    'goods': goods, 'freight': D(sheet.freight_insurance), 'duty': D(sheet.import_duty), 'qc': D(sheet.qc_calibration),
                    'warranty': D(sheet.warranty_provision)}))
        version = self._approved_version(product, company)
        if version and not version.legacy and version.purchase_cost > 0 and not version.cost_analysis_id:
            date = self._local_date(version.approved_at, company)
            to_company = D(self._rate(version.currency_id, company, date) or 0)
            cost = D(version.purchase_cost) * D(version.fx_rate or 1) * to_company
            if cost > 0:
                validity = version.validity_ids.filtered(lambda v: v.is_current and v.kind == 'purchase_cost')[:1]
                expires = self._local_date(validity.valid_until - timedelta(seconds=1), company) if validity.valid_until else None
                foreign_doc = version.cost_currency_id != company.currency_id
                out.append(self._candidate(
                    'offer_version', cost, version, date, expires=expires, foreign=cost if foreign_doc else ZERO, currency=version.cost_currency_id,
                    base_rate=D(version.fx_rate or 1) * to_company, company=company, parts={'goods': cost}))
        return out

    def _stock_costs(self, product, company, on_hand):
        """on_hand=True: nilai persediaan yang benar-benar ada. False: biaya pada kartu produk tanpa stok."""
        cost, method = D(product.standard_price), product.product_variant_id.cost_method
        if cost <= 0 or len(product.product_variant_ids) != 1:
            return []
        in_stock = product.type != 'service' and product.qty_available > 0 and method in ('fifo', 'average')
        if in_stock != on_hand:
            return []
        variant = product.product_variant_id
        move = self.env['stock.move'].sudo().search([('product_id', '=', variant.id), ('state', '=', 'done'), ('company_id', '=', company.id),
                                                     ('location_id.usage', '!=', 'internal'), ('location_dest_id.usage', '=', 'internal')],
                                                    order='date desc', limit=1)
        value = self.env['product.value'].sudo().search([('product_id', '=', variant.id), ('company_id', '=', company.id)], order='date desc', limit=1)
        dates = [d for d in (move.date, value.date) if d]
        source = {'fifo': 'stock_fifo', 'average': 'stock_avg'}[method] if on_hand else 'standard_price'
        return [self._candidate(source, cost, product, self._local_date(max(dates), company) if dates else None, company=company,
                                cap='high' if on_hand else 'medium', flags=[] if on_hand else ['not_landed'], parts={'goods': cost})]

    def _supplier_costs(self, product, company, qty):
        """Harga beli mentah (belum mendarat): kutipan pemasok yang sudah diverifikasi, lalu daftar harga pemasok."""
        def raw(source, record, price, currency, date, expires, ref):
            rate = self._rate(currency, company, date)
            if rate is None:
                return self._candidate(source, ZERO, record, date, company=company, currency=currency, ref=ref, flags=['no_rate'])
            cost = D(price) * D(rate)
            return self._candidate(source, cost, record, date, expires=expires, foreign=cost if currency != company.currency_id else ZERO,
                                   currency=currency, base_rate=rate, company=company, cap='medium', flags=['not_landed'], ref=ref, parts={'goods': cost})

        quotes, sellers = [], []
        lines = self.env['pi.supplier.quotation.line'].sudo().search([
            ('product_tmpl_id', '=', product.id), ('company_id', '=', company.id), ('unit_price', '>', 0),
            ('quotation_state', 'in', ('verified', 'valid', 'expiring', 'expired'))])
        lines = lines.filtered(lambda r: D(r.min_qty) <= qty) or lines
        line = lines.sorted(lambda r: (r.quotation_id.received_at, r.min_qty, r.id), reverse=True)[:1]
        if line:
            quotes.append(raw('sourcing_quote', line, line.unit_price, line.currency_id, self._local_date(line.quotation_id.received_at, company),
                              line.quotation_id.valid_until_date, line.quotation_id.display_name))
        infos = product.seller_ids.filtered(lambda s: s.price > 0 and (not s.company_id or s.company_id == company))
        infos = infos.filtered(lambda s: D(s.min_qty) <= qty) or infos
        if infos:
            info = infos.sorted(lambda s: (bool(s.date_end) and s.date_end < self._today(company), s.sequence, -s.min_qty, s.id))[:1]
            price = D(info.price_discounted) * D(product.uom_id.factor) / D((info.uom_id or product.uom_id).factor)
            sellers.append(raw('supplier_info', info, price, info.currency_id, info.date_start or self._local_date(info.write_date, company),
                               info.date_end, info.partner_id.display_name))
        return quotes, sellers

    @api.model
    def _find_cost(self, product, company, qty):
        """(kandidat terpilih atau None, [kandidat tanpa kurs]). Urutan: dokumen biaya → stok → kutipan → harga pemasok → kartu produk.
        Biaya yang masih berlaku didahulukan atas yang kedaluwarsa; di antara dokumen, yang terbaru menang."""
        product = product.sudo().with_company(company)
        today = self._today(company)
        quotes, sellers = self._supplier_costs(product, company, qty)
        tiers = [sorted(self._document_costs(product, company), key=lambda c: (c['date'] or today, c['source'] == 'sourcing_quote'), reverse=True),
                 self._stock_costs(product, company, True), quotes, sellers, self._stock_costs(product, company, False)]
        flat = [c for tier in tiers for c in tier]
        usable = [c for c in flat if c['base'] > 0]
        current = [c for c in usable if not (c['expires'] and c['expires'] < today)]
        return (current or usable or [None])[0], [c for c in flat if 'no_rate' in c['flags']]

    def _active_cost(self, ctx, profile):
        """HPP per satuan harga, sudah memuat penyangga kurs dan penyangga keusangan, beserta keyakinannya."""
        found, no_rate = self._find_cost(ctx['product'], ctx['company'], ctx['qty'] * ctx['factor'])
        if not found:
            return None, no_rate
        flags, foreign, current_rate, fx_change = list(found['flags']), found['foreign'], found['base_rate'], ZERO
        if foreign > 0:
            rate = self._rate(found['currency'], ctx['company'], ctx['today'])
            if rate is None:
                flags.append('no_rate')
            else:
                current_rate = D(rate)
                fx_change = (current_rate - found['base_rate']) / found['base_rate']
        if found['date']:
            age = max((ctx['today'] - found['date']).days, 0)
        else:
            age = None
            flags.append('unknown_date')
        level, reasons = calc.freshness(age or 0, profile.cost_fresh_days, profile.cost_stale_days,
                                        expired=bool(found['expires'] and found['expires'] < ctx['today']), fx_change=fx_change,
                                        fx_threshold=pct(profile.fx_spike_threshold_pct))
        level = calc.worst(level, found['cap'], 'low' if {'basis_changed', 'no_rate'} & set(flags) else None, 'medium' if 'unknown_date' in flags else None)
        # Kurs naik: bagian asing dinilai pada kurs hari ini. Kurs turun: tetap kurs dasar (lantai tidak ikut turun).
        used_rate = max(found['base_rate'], current_rate)
        exposed = foreign * used_rate / found['base_rate'] if foreign > 0 else ZERO
        buffer = (found['buffer'] if found['buffer'] is not None else pct(profile.fx_buffer_pct)) if foreign > 0 else ZERO
        unit = found['base'] - foreign + exposed * (ONE + buffer)
        stale = pct(profile.stale_buffer_pct) if level != 'high' else ZERO
        unit *= (ONE + stale) * ctx['factor']
        return dict(found, unit=unit, age=age, confidence=level, codes=(reasons + flags) or ['fresh'], buffer=buffer, stale_buffer=stale,
                    current_rate=current_rate, fx_change=fx_change), no_rate

    # ------------------------------------------------------------------ harga disetujui & riwayat menang/kalah
    @api.model
    def _approved_version(self, product, company):
        """Versi penawaran yang menentukan kelayakan sekarang (aturan pi_core). Satu-satunya sumber harga disetujui."""
        version = self.env['pi.commercial.service'].sudo().with_company(company).get_offer_version(product.sudo())
        return version.sudo() if version else self.env['pi.offer.version'].sudo()

    def _approved_price(self, ctx):
        version = self._approved_version(ctx['product'], ctx['company'])
        if not version:
            return ZERO
        price = version._unit_price_for(float(ctx['qty'] * ctx['factor']))
        if version.currency_id != ctx['currency']:
            price = version.currency_id._convert(price, ctx['currency'], ctx['company'], ctx['today'])
        return D(price) * ctx['factor']

    def _winloss(self, ctx, profile):
        """Harga penjualan yang menang dan jumlah yang kalah pada jendela riwayat; penawaran dari inquiry ini sendiri tidak dihitung."""
        since = self.env.cr.now() - timedelta(days=profile.winloss_window_days)
        own = ctx['inquiry'].line_ids.sale_line_id.ids
        lines = self.env['sale.order.line'].sudo().search([
            ('product_id.product_tmpl_id', '=', ctx['product'].id), ('company_id', '=', ctx['company'].id), ('order_id.date_order', '>=', since),
            ('state', 'in', ('sale', 'cancel')), ('product_uom_qty', '>', 0), ('price_subtotal', '>', 0), ('id', 'not in', own)], order='id desc', limit=1000)
        prices, customers, lost = [], set(), 0
        for line in lines:
            if line.state == 'cancel':
                lost += 1
                continue
            unit = D(line.price_subtotal) / D(line.product_uom_qty) * D(ctx['uom'].factor) / D(line.product_uom_id.factor)
            if line.currency_id != ctx['currency']:
                unit = D(line.currency_id._convert(float(unit), ctx['currency'], ctx['company'], line.order_id.date_order.date(), round=False))
            prices.append(unit)
            customers.add(line.order_id.partner_id.commercial_partner_id.id)
        lost += self.env['pi.inquiry.line'].sudo().search_count([
            ('product_tmpl_id', '=', ctx['product'].id), ('company_id', '=', ctx['company'].id), ('inquiry_id.state', '=', 'lost'),
            '|', ('sale_line_id', '=', False), ('sale_line_id.state', '!=', 'cancel'), ('create_date', '>=', since)])
        return calc.WinLoss(won=len(prices), lost=lost, customers=len(customers), prices=tuple(prices))

    # ------------------------------------------------------------------ inti
    @api.model
    def _calculate(self, ctx):
        """Hasil mentah (Decimal, memuat biaya). JANGAN dikirim ke klien; pakai `_public`."""
        out = {'status': 'none', 'message': False, 'cost': None, 'approved_price': ZERO, 'floor_price': ZERO, 'result': None,
               'confidence': False, 'requires_reconfirm_cost': False, 'winloss': calc.WinLoss(), 'profile': self.env['pi.pricing.profile']}
        if not ctx['product']:
            return out
        out['approved_price'] = out['floor_price'] = self._approved_price(ctx)
        profile = out['profile'] = self.env['pi.pricing.profile']._resolve(ctx['product'], ctx['company'])
        if not profile:
            return dict(out, status='config_error', message=self.env._('Belum ada profil harga global. Minta Finance membuatnya di Komersial ▸ Profil Harga.'))
        cost, no_rate = self._active_cost(ctx, profile)
        if not cost:
            message = self.env._('Biaya produk ini belum ada. Klik "Minta Sourcing".')
            if no_rate:
                message = self.env._('Harga beli ada dalam %s, tetapi kursnya belum diisi. Minta Finance melengkapi tabel kurs.',
                                     ', '.join(sorted({c['currency'].name for c in no_rate})))
            return dict(out, status='pending_sourcing', message=message, confidence='low')
        variable = calc.variable_pct(pct(profile.cost_of_money_monthly_pct), ctx['top_days'], pct(profile.admin_commission_pct))
        winloss = self._winloss(ctx, profile)
        rules = self.env['pi.pricing.rule']._applicable(ctx)
        out.update(cost=cost, winloss=winloss, confidence=cost['confidence'], requires_reconfirm_cost=cost['confidence'] == 'low', rules=rules)
        try:
            result = calc.compute(calc.PricingInput(
                unit_cost=cost['unit'], floor_margin=pct(profile.floor_margin_pct), target_margin=pct(profile.target_margin_pct),
                list_uplift=pct(profile.list_uplift_pct), rounding_step=D(profile.rounding_step), variable=variable,
                modifiers=rules._to_modifiers(ctx['qty']), max_negative=pct(profile.max_negative_modifier_pct),
                max_positive=pct(profile.max_positive_modifier_pct), approved_price=out['approved_price'], qty=ctx['qty'], winloss=winloss))
        except calc.PricingConfigError:
            return dict(out, status='config_error', message=self.env._(
                'Margin dan biaya variabel pada profil harga terlalu tinggi untuk termin ini. Minta Finance memeriksa profil harga.'))
        limits = [d for d in (cost['expires'],) if d and d >= ctx['today']]
        version = self._approved_version(ctx['product'], ctx['company'])
        for validity in version.validity_ids.filtered(lambda v: v.is_current and v.kind in ('selling_price', 'product_offer')):
            until = self._local_date(validity.valid_until - timedelta(seconds=1), ctx['company'])
            if until >= ctx['today']:
                limits.append(until)
        until = min([ctx['today'] + timedelta(days=profile.validity_days), *limits])
        return dict(out, status='ok', result=result, floor_price=result['floor']['price'], valid_until=until,
                    validity_days=(until - ctx['today']).days, variable=variable)

    @api.model
    def _profit_at(self, res, price, qty):
        """Margin dan laba pada harga tertentu; None bila biaya belum diketahui."""
        if res['status'] != 'ok' or not price:
            return None
        return calc.outcome(D(price), res['result']['direct_cost'], res['result']['variable'], qty)

    def _reason_texts(self, res):
        cost = res['cost']
        return [REASONS[c].format(age=cost['age']) for c in cost['codes']] if cost else []

    @api.model
    def _status_for(self, res, price, override_ok=False):
        if res['status'] == 'none':
            return 'none'
        if price and res['floor_price'] and price < res['floor_price']:
            return 'approved_override' if override_ok else 'below_floor_pending_approval'
        if res['status'] != 'ok':
            return res['status']
        return 'ready' if res['confidence'] == 'high' else 'check_cost'

    @api.model
    def _anchor_price(self, res, kind):
        return res['result'][kind]['price'] if res['status'] == 'ok' and kind in ('floor', 'recommended', 'list') else ZERO

    # ------------------------------------------------------------------ keluaran untuk layar
    def _money(self, value, ctx):
        return formatLang(self.env, float(value), currency_obj=ctx['currency'])

    def _percent(self, fraction, digits=2):
        return formatLang(self.env, float(fraction * 100), digits=digits)

    def _taxes(self, ctx, price):
        """(pajak, total) per satuan menurut pajak jual produk dan posisi fiskal pelanggan."""
        taxes = ctx['product'].taxes_id.filtered(lambda t: t.company_id in ctx['company'].parent_ids)
        fiscal = self.env['account.fiscal.position'].sudo().with_company(ctx['company'])._get_fiscal_position(ctx['partner']) if ctx['partner'] else None
        if fiscal:
            taxes = fiscal.map_tax(taxes)
        if not taxes:
            return None
        data = taxes.compute_all(float(price), currency=ctx['currency'], quantity=1.0, product=ctx['product'].product_variant_id,
                                 partner=ctx['partner'], handle_price_include=False)
        return D(data['total_included']) - price, D(data['total_included'])

    @api.model
    def _public(self, res, ctx, price=ZERO, source=None, override_ok=False):
        """Payload untuk klien. Tanpa hak biaya: tidak ada HPP, margin, laba, kurs, persentase aturan, maupun nama pemasok."""
        can_cost = self.env.su or self.env.user.has_group(COST)
        price = D(price)
        if not price and res['status'] == 'ok':
            source = source if source in ('floor', 'list') else 'recommended'
            price = self._anchor_price(res, source)
        elif price and source in ('floor', 'list', 'recommended') and res['status'] == 'ok':
            price = self._anchor_price(res, source)   # harga otomatis mengikuti jangkar terbaru
        source = source or ('manual' if price else False)
        status = self._status_for(res, price, override_ok)
        out = {
            'status': status, 'message': res['message'], 'can_view_cost': can_cost, 'currency_id': ctx['currency'].id, 'qty': float(ctx['qty']),
            'uom': ctx['uom'].name or '', 'top_days': ctx['top_days'], 'stock_status': ctx['stock_status'], 'confidence': res['confidence'],
            'confidence_reasons': self._reason_texts(res), 'requires_reconfirm_cost': res['requires_reconfirm_cost'],
            'selected': {'value': float(price), 'display': self._money(price, ctx) if price else '', 'source': source,
                         'confidence': res['confidence'] if source in ('floor', 'recommended', 'list') else 'high'},
            'approved_price': float(res['approved_price']), 'approved_display': self._money(res['approved_price'], ctx) if res['approved_price'] else '',
            'floor_price': float(res['floor_price']), 'floor_display': self._money(res['floor_price'], ctx) if res['floor_price'] else '',
            'anchors': [], 'modifiers': [], 'factors': [], 'band': None, 'winloss': None, 'cap_applied': False}
        if price and res['floor_price'] and price < res['floor_price']:
            out['gap'] = {'amount_display': self._money(res['floor_price'] - price, ctx),
                          'pct': self._percent((res['floor_price'] - price) / res['floor_price'])}
        if can_cost and price:
            profit = self._profit_at(res, price, ctx['qty'])
            if profit:
                out['selected'].update(margin_pct=self._percent(profit['margin']), net_profit_display=self._money(profit['net_profit'], ctx), loss=profit['net_profit'] < 0)
        if res['status'] != 'ok':
            return out
        result, cost = res['result'], res['cost']
        for kind, label in ANCHORS:
            anchor = result[kind]
            tax = self._taxes(ctx, anchor['price'])
            item = {'kind': kind, 'label': label, 'price': float(anchor['price']), 'display': self._money(anchor['price'], ctx),
                    'tax_display': self._money(tax[0], ctx) if tax else False, 'total_display': self._money(tax[1], ctx) if tax else False}
            if can_cost:
                item.update(margin_pct=self._percent(anchor['margin']), net_profit_display=self._money(anchor['net_profit'], ctx))
            out['anchors'].append(item)
        out['band'] = self._band(result, price)
        out.update(cap_applied=result['cap_applied'], floor_from_approved=result['floor_from_approved'], valid_until=str(res['valid_until']),
                   valid_until_display=format_date(self.env, res['valid_until']), validity_days=res['validity_days'],
                   cost={'source': SOURCE_LABELS.get(cost['source'], cost['source']), 'age': cost['age']})
        used = {m.key for m in result['applied']}
        for modifier in (*result['applied'], *result['skipped']):
            item = {'name': modifier.name, 'applied': modifier.key in used,
                    'direction': 'up' if modifier.delta > 0 or (not modifier.delta and modifier.addon) else 'down' if modifier.delta < 0 else 'none'}
            if can_cost:
                item.update(delta_pct=self._percent(modifier.delta) if modifier.delta else '', addon_display=self._money(modifier.addon, ctx) if modifier.addon else '')
            out['modifiers'].append(item)
        stats = res['winloss']
        out['winloss'] = {'won': stats.won, 'lost': stats.lost, 'customers': stats.customers, 'min_customers': calc.MIN_CUSTOMERS,
                          'enough': stats.customers >= calc.MIN_CUSTOMERS, 'used': result['blended'],
                          'median_display': self._money(result['won_median'], ctx) if stats.customers >= calc.MIN_CUSTOMERS and result['won_median'] else '',
                          'window': res['profile'].winloss_window_days}
        if can_cost:
            out['factors'] = self._cost_factors(res, ctx)
            out['cost']['ref'] = cost['ref']
        return out

    def _band(self, result, price):
        """Posisi 0–100 untuk pita harga; tidak memuat angka yang belum tampil di kartu."""
        floor, recommended, top = (result[k]['price'] for k in ('floor', 'recommended', 'list'))
        spread = max(top - floor, floor * D('0.05'))
        low, high = min(floor - spread * D('0.5'), price or floor), max(top + spread * D('0.15'), price)
        return {k: float(round((v - low) / (high - low) * 100, 2)) if v else None
                for k, v in (('floor', floor), ('recommended', recommended), ('list', top), ('current', price))}

    def _cost_factors(self, res, ctx):
        cost, result, profile = res['cost'], res['result'], res['profile']
        names = {'goods': 'Harga barang', 'freight': 'Freight', 'insurance': 'Asuransi', 'duty': 'Bea masuk', 'excise': 'Cukai', 'handling': 'Biaya lokal',
                 'other': 'Biaya lain', 'qc': 'QC & kalibrasi', 'warranty': 'Cadangan garansi', 'vat_import': 'PPN impor', 'pph22': 'PPh 22 impor'}
        rows = [{'label': names.get(k, k), 'value': self._money(v * ctx['factor'], ctx)} for k, v in cost['parts'].items() if v]

        def percent(value):
            return self._percent(value) + '%'

        if cost['foreign'] > 0:
            rows.append({'label': f"Kurs {cost['currency'].name} (dasar → hari ini)",
                         'value': f"{formatLang(self.env, float(cost['base_rate']), digits=2)} → {formatLang(self.env, float(cost['current_rate']), digits=2)} "
                                  f"({percent(cost['fx_change'])})"})
            rows.append({'label': 'Penyangga kurs', 'value': percent(cost['buffer'])})
        if cost['stale_buffer']:
            rows.append({'label': 'Penyangga biaya tidak segar', 'value': percent(cost['stale_buffer'])})
        rows += [{'label': 'HPP dipakai / satuan', 'value': self._money(cost['unit'], ctx), 'strong': True}]
        addon = result['direct_cost'] - cost['unit']
        if addon:
            rows.append({'label': 'Biaya tambahan', 'value': self._money(addon, ctx)})
        rows += [{'label': f"Biaya modal termin {ctx['top_days']} hari + administrasi", 'value': percent(result['variable'])},
                 {'label': 'Margin target setelah penyesuaian', 'value': percent(result['effective_margin'])},
                 {'label': 'Profil harga', 'value': profile.name}]
        return rows

    # ------------------------------------------------------------------ log
    @api.model
    def _log_values(self, res, ctx, line):
        def dump(data):
            return json.dumps(data, ensure_ascii=False, default=str, sort_keys=True)

        cost, result, stats = res['cost'], res['result'], res['winloss']
        inputs = {'product_tmpl_id': ctx['product'].id, 'qty': ctx['qty'], 'uom_id': ctx['uom'].id, 'partner_id': ctx['partner'].id,
                  'payment_term_id': ctx['payment_term'].id, 'top_days': ctx['top_days'], 'priority': ctx['priority'],
                  'stock_status': ctx['stock_status'], 'addon_ids': ctx['addons'].ids}
        vals = {'line_id': line.id, 'inquiry_id': line.inquiry_id.id, 'product_tmpl_id': ctx['product'].id, 'partner_id': ctx['partner'].id,
                'company_id': ctx['company'].id, 'currency_id': ctx['currency'].id, 'user_id': self.env.uid, 'calculated_at': self.env.cr.now(),
                'qty': float(ctx['qty']), 'uom_id': ctx['uom'].id, 'status': res['status'], 'message': res['message'],
                'floor_price': float(res['floor_price']), 'approved_price': float(res['approved_price']), 'confidence': res['confidence'],
                'confidence_reason': '\n'.join(self._reason_texts(res)), 'requires_reconfirm_cost': res['requires_reconfirm_cost'],
                'input_snapshot': dump(inputs), 'profile_id': res['profile'].id,
                'winloss_snapshot': dump({'won': stats.won, 'lost': stats.lost, 'customers': stats.customers})}
        if cost:
            vals.update(cost_source=SOURCE_LABELS.get(cost['source'], cost['source']), unit_cost=float(cost['unit']), cost_snapshot=dump(
                {**{k: cost[k] for k in ('source', 'model', 'id', 'ref', 'base', 'foreign', 'base_rate', 'current_rate', 'fx_change', 'buffer',
                                         'stale_buffer', 'unit', 'date', 'expires', 'age', 'codes', 'parts')},
                 'currency': cost['currency'].name if cost['currency'] else ctx['currency'].name}))
        if result:
            used = {m.key for m in result['applied']}
            vals.update(
                engine_floor_price=float(result['engine_floor']), recommended_price=float(result['recommended']['price']),
                list_price=float(result['list']['price']), direct_cost=float(result['direct_cost']), variable_cost_pct=float(result['variable'] * 100),
                effective_margin_pct=float(result['effective_margin'] * 100), cap_applied_flag=result['cap_applied'],
                validity_days=res['validity_days'], valid_until=res['valid_until'],
                modifiers_snapshot=dump([{'id': m.key, 'name': m.name, 'group': m.group, 'mode': m.mode, 'delta': m.delta, 'addon': m.addon,
                                          'applied': m.key in used} for m in (*result['applied'], *result['skipped'])]))
            for kind, _label in ANCHORS:
                vals[f'{kind}_margin_pct'] = float(result[kind]['margin'] * 100)
                vals[f'{kind}_net_profit'] = float(result[kind]['net_profit'])
        # Umur biaya tidak masuk sidik: hitung ulang harian tanpa perubahan hasil tidak menambah log.
        mark = {k: v for k, v in vals.items() if k not in ('calculated_at', 'user_id', 'confidence_reason', 'cost_snapshot', 'valid_until', 'validity_days')}
        vals['fingerprint'] = hashlib.sha256(dump(mark).encode()).hexdigest()
        return vals

    # ------------------------------------------------------------------ biaya berubah → baris inquiry terbuka dihitung ulang
    @api.model
    def _refresh_products(self, products, company):
        if not products:
            return
        self.env['pi.inquiry.line'].sudo().search([
            ('product_tmpl_id', 'in', products.ids), ('company_id', '=', company.id), ('sale_line_id', '=', False),
            ('inquiry_id.state', 'not in', ('won', 'lost', 'cancelled'))])._pricing_run()

    @on_event('pi.cost.approved')
    def _handle_cost_approved_for_pricing(self, event, payload):
        self._refresh_products(self.env['product.template'].browse(payload.get('product_tmpl_id')).exists(), event.company_id)

    @on_event('pi.cost.changed')
    def _handle_cost_changed_for_pricing(self, event, payload):
        analysis = self.env['pi.cost.analysis'].sudo().browse(event.res_id).exists() if event.res_model == 'pi.cost.analysis' else None
        if analysis:
            self._refresh_products(analysis.product_tmpl_id, event.company_id)

    @on_event('pi.offer.version.activated')
    def _handle_version_activated_for_pricing(self, event, payload):
        self._refresh_products(self.env['product.template'].browse(payload.get('product_tmpl_id')).exists(), event.company_id)
