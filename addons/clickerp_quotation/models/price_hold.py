"""Batas harga di penawaran: baris di bawah batas ditahan saat dikirim atau dikonfirmasi sampai diskonnya disetujui.

Batasnya dihitung mesin harga yang sama dengan Inquiry. Harga yang sudah lolos saat dikirim tidak ditahan lagi saat dikonfirmasi,
meskipun biaya naik sesudahnya: pelanggan memegang penawaran yang sah.

Setelah pesanan dikonfirmasi, yang ditahan hanya perubahan yang menambah risiko dibanding isi sebelumnya. Jalan keluarnya tetap “Ajukan Diskon”."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_pi_core.models.util import INTERNAL, internal, is_internal
from odoo.addons.clickerp_pi_pricing.lib.calculator import D, override_tier

LINE_TERMS = {'product_id', 'product_uom_qty', 'product_uom_id', 'price_unit', 'discount', 'tax_ids'}
ORDER_TERMS = {'partner_id', 'state', 'currency_id', 'pricelist_id', 'payment_term_id', 'order_line'}


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    quote_cleared_price = fields.Float('Harga yang Sudah Lolos', readonly=True, copy=False, help='Harga bersih saat penawaran terakhir dikirim.')

    def _quote_net_price(self):
        self.ensure_one()
        return self.currency_id.round(self.price_unit * (1 - (self.discount or 0.0) / 100))

    def _quote_price_checked(self):
        """Baris yang harganya diperiksa. Bagian paket, hadiah promo, ongkos kirim, dan uang muka diatur di tempat lain."""
        self.ensure_one()
        product = self.product_id
        return bool(product and not self.display_type and not self.is_downpayment and product.type != 'combo' and not self.combo_item_id
                    and not self._is_delivery() and not ('is_reward_line' in self._fields and self.is_reward_line)
                    and self.product_uom_qty > 0 and self.price_unit >= 0)

    def _quote_limit(self, price=None, qty=None):
        """Nilai satu harga bersih (mata uang penawaran, dasar yang sama dengan Harga Satuan) terhadap batasnya. `qty` kosong = jumlah di baris.

        `tier` kosong = boleh langsung. Bila batas tidak dapat dihitung, pembandingnya daftar harga dan penyetujunya tingkat tertinggi."""
        self.ensure_one()
        line = self.sudo()
        order, company, currency = line.order_id, line.company_id or self.env.company, line.currency_id
        price = line._quote_net_price() if price is None else price
        Service = self.env['pi.pricing.service'].sudo()
        source = self.env['pi.inquiry.line'].sudo().search([('sale_line_id', '=', line.id)], limit=1) if line.id else self.env['pi.inquiry.line'].sudo()
        ctx = Service._context(
            line.product_id.product_tmpl_id, line.product_uom_qty if qty is None else qty, line.product_uom_id, company, partner=order.partner_id,
            payment_term=order.payment_term_id, priority=source.inquiry_id.priority or '0', inquiry=source.inquiry_id, addons=source.pricing_addon_ids)
        res = Service._calculate(ctx)
        # Batas dihitung sebelum PPN; Harga Satuan bisa sudah memuat pajak.
        before_tax = price
        if price and any(line.tax_ids.flatten_taxes_hierarchy().mapped('price_include')):
            before_tax = line.tax_ids.compute_all(price, currency=currency, quantity=1.0, product=line.product_id, partner=order.partner_id)['total_excluded']
        floor = company.currency_id._convert(float(res['floor_price']), currency, company, ctx['today'], round=False)
        if not floor:
            normal = line._get_pricelist_price()
            below = currency.compare_amounts(price, normal) < 0
            return {'known': False, 'limit': normal, 'below': below, 'gap': max(normal - price, 0.0), 'gap_pct': (normal - price) / normal * 100 if below else 0.0,
                    'tier': 'l2' if below else False, 'profit': None}
        own_price = currency._convert(before_tax, company.currency_id, company, ctx['today'], round=False)
        profit = Service._profit_at(res, own_price, ctx['qty'])
        below = currency.compare_amounts(before_tax, floor) < 0
        gap, gap_pct, tier = override_tier(D(before_tax), D(floor), profit['net_profit'] if profit else D(-1))
        limit = currency.round(floor * price / before_tax if before_tax else floor)
        return {'known': True, 'limit': limit, 'below': below, 'gap': max(limit - price, 0.0), 'gap_pct': float(gap_pct * 100) if below else 0.0,
                'tier': tier if below else False, 'profit': profit}

    def _quote_held(self):
        """Baris yang harganya di bawah batas, belum disetujui, dan belum pernah lolos pada harga ini."""
        held = self.browse()
        for line in self.filtered(lambda l: l._quote_price_checked()):
            cleared = line.sudo().quote_cleared_price
            if cleared and line.currency_id.compare_amounts(line._quote_net_price(), cleared) >= 0:
                continue
            if not line._pi_override_valid() and line._quote_limit()['below']:
                held |= line
        return held

    def _quote_discount_of(self, price_unit, price):
        """Persen potongan dari harga satuan baris ini, dibulatkan."""
        self.ensure_one()
        full = self.price_unit or price_unit
        return round(min(max((1 - price / full) * 100, 0.0), 100.0), 2) if full else 0.0

    def _quote_agreed(self):
        """Harga yang disetujui penyetuju dan masih menjadi dasar baris ini, atau kosong."""
        self.ensure_one()
        override = self.sudo().pi_price_override_id
        return override if (override.state == 'approved' and override.min_qty and override.product_tmpl_id == self.product_id.product_tmpl_id
                            and override.uom_id == self.product_uom_id and override.partner_id == self.order_id.partner_id) else override.browse()

    def _quote_agreed_text(self):
        """“Mesin A: harga khususnya disetujui untuk minimal 10 Unit”, untuk baris yang tertahan karena jumlahnya."""
        texts = []
        for line in self:
            agreed = line._quote_agreed()
            if not agreed or agreed._allows_qty(line.product_uom_qty):
                continue
            low = line.product_uom_id.compare(line.product_uom_qty, agreed.min_qty) < 0
            text = self.env._('harga khusus %(p)s disetujui untuk minimal %(q)s %(u)s') if low else self.env._('harga khusus %(p)s disetujui untuk maksimal %(q)s %(u)s')
            texts.append(text % {'p': line.product_id.name, 'q': f'{agreed.min_qty if low else agreed.max_qty:.4f}'.rstrip('0').rstrip('.'), 'u': line.product_uom_id.name})
        return ' ' + self.env._('Catatan: %s.', '; '.join(texts)) if texts else ''

    def _quote_change_is_safe(self, old):
        """Benar bila baris pesanan terkonfirmasi ini tidak lebih berisiko daripada isinya sebelum diubah (`old`)."""
        self.ensure_one()
        if not old or not old['checked'] or (self.product_id, self.product_uom_id) != (old['product'], old['uom']):
            return False
        if self.currency_id.compare_amounts(self._quote_net_price(), old['price']) < 0:
            return False
        change = self.product_uom_id.compare(self.product_uom_qty, old['qty'])
        if change and self._quote_agreed()[:1] and not self._pi_override_valid():
            return False    # jumlahnya keluar dari yang disetujui penyetuju
        # Jumlah yang berkurang menaikkan batasnya. Yang sejak awal sudah di bawah batas tidak ditahan lagi karenanya.
        return not change or change < 0 and self._quote_limit(old['price'], old['qty'])['below']

    # ------------------------------------------------------------------ CRUD
    def _quote_guard_cleared(self, vals_list):
        if any(vals.get('quote_cleared_price') for vals in vals_list) and not is_internal(self.env):
            raise AccessError(self.env._('Tanda harga lolos hanya diisi oleh sistem saat penawaran dikirim.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._quote_guard_cleared(vals_list)
        lines = super().create(vals_list)
        before = lines.order_id._confirmed_before()
        for state in before.values():
            state['lines'] = {line_id: old for line_id, old in state['lines'].items() if line_id not in lines._ids}
        lines.order_id._check_confirmed_change(before)
        return lines

    def write(self, vals):
        self._quote_guard_cleared([vals])
        if {'product_id', 'product_uom_id', 'product_uom_qty'} & set(vals) and any(self.sudo().mapped('quote_cleared_price')):
            changed = self.filtered(lambda l: any(
                name in vals and (l[name].id if l._fields[name].type == 'many2one' else l[name]) != vals[name]
                for name in ('product_id', 'product_uom_id', 'product_uom_qty')))
            super(SaleOrderLine, changed.sudo()).write({'quote_cleared_price': 0.0})
        if not LINE_TERMS & set(vals):
            return super().write(vals)
        before = self.order_id._confirmed_before()
        result = super().write(vals)
        self.order_id._check_confirmed_change(before)
        self.order_id._sync_discounts()
        return result

    def unlink(self):
        orders = self.order_id
        result = super().unlink()
        orders.exists()._sync_discounts()
        return result


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    quote_revision = fields.Integer('Revisi', readonly=True, copy=False)
    quote_hold_note = fields.Char(compute='_compute_quote_hold_note', compute_sudo=False)
    discount_ids = fields.One2many('clickerp.quotation.discount', 'order_id', 'Pengajuan Diskon')
    discount_count = fields.Integer('Jumlah Pengajuan Diskon', compute='_compute_discount_state', compute_sudo=True)
    discount_pending = fields.Boolean('Diskon Menunggu Keputusan', compute='_compute_discount_state', search='_search_discount_pending', compute_sudo=True)

    @api.depends('discount_ids.state')
    def _compute_discount_state(self):
        for order in self:
            order.discount_count = len(order.discount_ids)
            order.discount_pending = 'pending' in order.discount_ids.mapped('state')

    @api.model
    def _search_discount_pending(self, operator, value):
        if operator != 'in':
            return NotImplemented
        pending = self.env['clickerp.quotation.discount'].sudo().search([('state', '=', 'pending')]).order_id.ids
        return [('id', 'in' if True in value else 'not in', pending)]

    @api.depends('state')   # sengaja tidak mengikuti tiap ketikan: batas dihitung ulang saat layar dibuka atau disimpan
    def _compute_quote_hold_note(self):
        for order in self:
            order.quote_hold_note = order._quote_price_message() if order.id and order.state in ('draft', 'sent') else False

    # ------------------------------------------------------------------ penahan
    def _quote_held_lines(self):
        self.ensure_one()
        return self.order_line._quote_held() if self._quote_hold_on() else self.order_line.browse()

    def _quote_hold_on(self):
        layout = self.env['clickerp.quotation.layout']._for(self.company_id)
        return (not layout or layout.hold_below_limit) and not self._quote_from_finished_work()

    def _quote_from_finished_work(self):
        """Tagihan tugas layanan lapangan: pekerjaannya sudah selesai, jadi tidak ada penawaran yang perlu ditahan."""
        Task = self.env.get('project.task')
        return bool(self._origin) and Task is not None and 'fsm_sale_order_id' in Task._fields and bool(
            Task.sudo().search_count([('fsm_sale_order_id', '=', self._origin.id)], limit=1))

    def _quote_hold_message(self):
        """Semua alasan penawaran belum boleh dikirim atau dikonfirmasi. Titik sambung untuk pemeriksaan lain."""
        return self._quote_price_message()

    def _quote_ready_text(self, revised=False):
        """Kalimat penutup setelah suatu pengajuan disetujui: siap dikirim, atau apa yang masih menahannya."""
        self.ensure_one()
        hold = self._quote_hold_message()
        if hold:
            return hold
        return self.env._('Revisi %s siap dikirim ulang.', self.quote_revision) if revised else self.env._('Penawaran siap dikirim.')

    def _quote_price_message(self):
        lines = self._quote_held_lines()
        if not lines:
            return False
        return self.env._('Harga di bawah batas: %s. Klik “Ajukan Diskon”, atau naikkan harganya, sebelum penawaran dikirim atau dikonfirmasi.',
                          ', '.join(dict.fromkeys(lines.product_id.mapped('name')))) + lines._quote_agreed_text()

    def _quote_check_hold(self, states=('draft', 'sent')):
        """Hanya untuk pengguna internal. Pelanggan di portal hanya bisa menyetujui penawaran yang sudah lolos dan terkirim."""
        if self.env.su or not self.env.user._is_internal():
            return
        for order in self.filtered(lambda o: o.state in states):
            message = order._quote_hold_message()
            if message:
                raise UserError(f'{order.name}: {message}' if len(self) > 1 else message)

    def action_quotation_send(self):
        self._quote_check_hold()
        return super().action_quotation_send()

    def action_confirm(self):
        self._quote_check_hold()
        return super(SaleOrder, self._quote_confirm_as()).action_confirm()

    def _quote_confirm_as(self):
        """Pelaksana konfirmasi setelah semua pemeriksaan atas nama pengguna lolos. Titik sambung untuk petugas tanpa hak modul penjualan."""
        return self

    # ------------------------------------------------------------------ setelah dikonfirmasi
    def _confirmed_fields(self):
        """Isian pesanan yang perubahannya diperiksa. Titik sambung untuk pemeriksaan lain."""
        return ORDER_TERMS

    def _confirmed_before(self):
        """{pesanan: isinya sekarang} untuk pesanan terkonfirmasi yang akan diubah pengguna internal. Kode sistem (`sudo`) tidak diperiksa."""
        if self.env.su or self.env.context.get('confirmed_change') is INTERNAL or not self.env.user._is_internal():
            return {}
        return {order: order._confirmed_state() for order in self if order.state == 'sale'}

    def _confirmed_state(self):
        self.ensure_one()
        return {'partner': self.partner_id, 'currency': self.currency_id, 'lines': {line.id: {
            'checked': line._quote_price_checked(), 'product': line.product_id, 'uom': line.product_uom_id, 'qty': line.product_uom_qty,
            'price': line._quote_net_price()} for line in self.order_line}}

    def _check_confirmed_change(self, before):
        for order in self.filtered(lambda o: o in before and o.state == 'sale'):
            message = order._confirmed_hold_message(before[order])
            if message:
                raise UserError(message)
            order._log_price_changes(before[order])

    def _confirmed_hold_message(self, before):
        """Alasan perubahan pada pesanan terkonfirmasi ini belum boleh disimpan. Titik sambung untuk pemeriksaan lain."""
        self.ensure_one()
        if not self._quote_hold_on():
            return False
        same_deal = (self.partner_id, self.currency_id) == (before['partner'], before['currency'])
        held = self.order_line.filtered(lambda l: not (same_deal and l._quote_change_is_safe(before['lines'].get(l.id))))._quote_held()
        if not held:
            return False
        return self.env._('Harga di bawah batas: %s. Pesanan ini sudah dikonfirmasi, jadi harganya hanya dapat turun lewat “Ajukan Diskon”. '
                          'Untuk barang baru atau jumlah lain, simpan dulu dengan harga normal, lalu ajukan diskonnya.',
                          ', '.join(dict.fromkeys(held.product_id.mapped('name')))) + held._quote_agreed_text()

    def _log_price_changes(self, before):
        self.ensure_one()
        for line in self.order_line:
            old = before['lines'].get(line.id)
            if old and old['checked'] and line.product_id == old['product'] and self.currency_id == before['currency'] \
                    and self.currency_id.compare_amounts(line._quote_net_price(), old['price']):
                money = [formatLang(self.env, value, currency_obj=self.currency_id) for value in (old['price'], line._quote_net_price())]
                self.message_post(body=self.env._('Harga %(p)s diubah: %(a)s → %(b)s.', p=line.product_id.name, a=money[0], b=money[1]))

    def write(self, vals):
        if vals.get('state') == 'sent':
            self._quote_check_hold(states=('draft', 'cancel'))
        elif vals.get('state') == 'sale':   # impor dan panggilan langsung tidak lewat `action_confirm`
            self._quote_check_hold()
        before = self._confirmed_before() if self._confirmed_fields() & set(vals) else {}
        # Baris diperiksa sekali setelah semuanya tersimpan, bukan di tengah penyimpanan.
        result = super(SaleOrder, self.with_context(confirmed_change=INTERNAL) if before else self).write(vals)
        self._check_confirmed_change(before)
        if vals.get('state') == 'sent':
            for line in self.sudo().order_line.filtered(lambda l: l._quote_price_checked()):
                internal(line).write({'quote_cleared_price': line._quote_net_price()})
        if ORDER_TERMS & set(vals):
            self._sync_discounts()
        return result

    def _sync_discounts(self):
        """Pengajuan yang masih menunggu gugur bila isi penawarannya berubah, supaya penyetuju tidak memutuskan angka lama."""
        if self.env.context.get('discount_applying'):
            return
        pending = self.env['clickerp.quotation.discount'].sudo().search([('order_id', 'in', self.ids), ('state', '=', 'pending')])
        for request in pending:
            if request._mismatch():
                request._invalidate()

    # ------------------------------------------------------------------ harga yang disetujui untuk jumlah lain
    discount_offer_note = fields.Char(compute='_compute_discount_offer_note', compute_sudo=True)

    def _discount_offers(self):
        """Baris pengajuan yang disetujui tetapi belum dipakai karena jumlah pesanannya tidak cocok. Pengajuan yang lebih baru menggantikannya."""
        self.ensure_one()
        offers, seen = self.env['clickerp.quotation.discount.line'].sudo(), set()
        if self.state not in ('draft', 'sent', 'sale') or self.state == 'sale' and self.locked:
            return offers
        for request in self.sudo().discount_ids.filtered(lambda d: d.state in ('pending', 'approved', 'direct')).sorted('id', reverse=True):
            for row in request.line_ids:
                line = row.order_line_id
                if not line or line.id in seen:
                    continue
                seen.add(line.id)
                if (request.state == 'approved' and not row.applied and (line.product_id, line.product_uom_id) == (row.product_id, row.uom_id)
                        and (request.partner_id, request.currency_id) == (self.partner_id, self.currency_id) and not (self.state == 'sale' and line.qty_invoiced)):
                    offers |= row
        return offers

    @api.depends('state', 'partner_id', 'currency_id', 'discount_ids.state', 'discount_ids.line_ids.applied', 'order_line.product_id', 'order_line.product_uom_id')
    def _compute_discount_offer_note(self):
        for order in self:
            rows = order._discount_offers() if order.id else ()
            order.discount_offer_note = rows and '; '.join(
                self.env._('%(p)s %(price)s, %(terms)s', p=row.product_id.name, price=formatLang(self.env, row.ok_price, currency_obj=row.currency_id), terms=row._ok_text())
                for row in rows) or False

    def action_use_approved_price(self):
        """Sales menerima jumlah yang diwajibkan penyetuju: jumlahnya disesuaikan dan harganya dipakai sekaligus."""
        self.ensure_one()
        self.check_access('write')
        self.env.cr.execute('SELECT id FROM sale_order WHERE id = %s FOR UPDATE', [self.id])
        self.invalidate_recordset(['state', 'locked'])
        rows = self._discount_offers()
        if not rows:
            raise UserError(self.env._('Tidak ada lagi harga yang disetujui untuk dipakai. Muat ulang halamannya.'))
        for request, group in rows.grouped('discount_id').items():
            request._apply(group)
        return True

    # ------------------------------------------------------------------ mengajukan
    def _discount_lines(self):
        """Baris yang harganya masih dapat diturunkan. Baris pesanan yang sudah difakturkan diurus lewat nota kredit."""
        return self.order_line.filtered(lambda l: l._quote_price_checked() and not (l.state == 'sale' and l.sudo().qty_invoiced))

    def _discount_blocker(self):
        """Alasan diskon belum dapat diajukan sekarang; False bila boleh."""
        self.ensure_one()
        if self.state == 'cancel':
            return self.env._('Diskon tidak dapat diajukan karena sudah dibatalkan.')
        if self.state == 'sale' and self.locked:
            return self.env._('Pesanan ini terkunci. Buka kuncinya dulu, lalu ajukan diskonnya.')
        if self.sudo().discount_pending:
            return self.env._('Pengajuan diskon untuk penawaran ini masih menunggu keputusan. Tarik dulu bila ingin mengubahnya.')
        if not self._discount_lines():
            if self.order_line.filtered(lambda l: l._quote_price_checked()):
                return self.env._('Semua baris sudah difakturkan. Potongan sesudah faktur dibuat lewat nota kredit.')
            return self.env._('Tambahkan produk berharga ke penawaran lebih dulu.')
        return False

    def action_request_discount(self):
        self.ensure_one()
        return self.env['clickerp.quotation.discount.wizard']._open(self)

    def action_view_discounts(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pengajuan Diskon'), 'res_model': 'clickerp.quotation.discount',
                'view_mode': 'list,form', 'domain': [('order_id', '=', self.id)]}
