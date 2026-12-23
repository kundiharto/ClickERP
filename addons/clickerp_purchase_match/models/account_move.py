"""Pencocokan 3 arah: order pembelian, barang diterima, dan tagihan vendor.

Jumlah diterima (termasuk retur) dan tautan baris tagihan ke baris order memakai data `purchase_stock` apa adanya.
Modul ini hanya membandingkan, memberi status, dan menahan pembayaran bila perusahaan memilihnya."""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import formatLang

BILLS = ('in_invoice', 'in_receipt')
SETTLED = ('partial', 'in_payment', 'paid', 'reversed')


class AccountMove(models.Model):
    _inherit = 'account.move'

    match_state = fields.Selection(
        [('matched', 'Cocok'), ('mismatch', 'Tidak Cocok'), ('no_order', 'Tanpa Order')], 'Pencocokan',
        compute='_compute_match_state', store=True, copy=False,
        help='Hasil membandingkan tagihan dengan order pembelian dan barang yang diterima.')
    match_details = fields.Html('Rincian Pencocokan', compute='_compute_match_details', compute_sudo=True, sanitize=False)
    match_issues = fields.Text('Alasan Tidak Cocok', compute='_compute_match_details', compute_sudo=True)
    match_hold = fields.Boolean('Pembayaran Ditahan', compute='_compute_match_hold', compute_sudo=True)
    match_receipt_count = fields.Integer('Jumlah Penerimaan', compute='_compute_match_receipt_count', compute_sudo=True)

    # ------------------------------------------------------------------ status
    @api.depends(
        'move_type', 'state', 'payment_state', 'currency_id', 'invoice_date', 'invoice_currency_rate',
        'company_id.match_qty_tolerance', 'company_id.match_price_tolerance',
        'invoice_line_ids.display_type', 'invoice_line_ids.quantity', 'invoice_line_ids.price_unit', 'invoice_line_ids.discount',
        'invoice_line_ids.price_subtotal', 'invoice_line_ids.product_uom_id', 'invoice_line_ids.is_downpayment', 'invoice_line_ids.purchase_line_id',
        'invoice_line_ids.purchase_line_id.product_qty', 'invoice_line_ids.purchase_line_id.qty_received',
        'invoice_line_ids.purchase_line_id.price_unit', 'invoice_line_ids.purchase_line_id.discount',
        'invoice_line_ids.purchase_line_id.price_subtotal', 'invoice_line_ids.purchase_line_id.uom_id',
        'invoice_line_ids.purchase_line_id.product_id.purchase_method',
        'invoice_line_ids.purchase_line_id.order_id.state', 'invoice_line_ids.purchase_line_id.order_id.currency_id',
        'invoice_line_ids.purchase_line_id.invoice_lines.quantity', 'invoice_line_ids.purchase_line_id.invoice_lines.price_subtotal',
        'invoice_line_ids.purchase_line_id.invoice_lines.move_id.state', 'invoice_line_ids.purchase_line_id.invoice_lines.move_id.payment_state')
    def _compute_match_state(self):
        for move in self:
            move.match_state = move._match_result()[0]

    @api.depends('match_state')
    def _compute_match_details(self):
        for move in self:
            rows = move._match_result()[1]
            move.match_issues = '\n'.join(f"{row['name']}: {text}" for row in rows for text in row['issues'])
            move.match_details = move._match_table(rows) if rows else False

    @api.depends('match_state', 'state', 'payment_state', 'company_id.match_policy', 'company_id.match_hold_no_order')
    def _compute_match_hold(self):
        for move in self:
            move.match_hold = move._match_payment_open() and move._match_is_held()

    def _compute_match_receipt_count(self):
        for move in self:
            move.match_receipt_count = len(move._match_receipts())

    # ------------------------------------------------------------------ perbandingan
    def _match_result(self):
        """(status, baris). Tiap baris: nama, angka pembanding, daftar `issues` (alasan), dan `note` (keterangan)."""
        self.ensure_one()
        lines = self.invoice_line_ids.filtered(lambda l: l.display_type == 'product')
        if self.move_type not in (*BILLS, 'in_refund') or not lines:
            return False, []
        if not lines.purchase_line_id:
            return 'no_order', []
        rows = []
        for po_line, group in lines.grouped('purchase_line_id').items():
            if not po_line:
                rows += [self._match_row_without_order(line) for line in group]
            elif self.move_type == 'in_refund':
                rows += self._match_refund_rows(po_line, group)
            else:
                rows += self._match_bill_rows(po_line, group)
        order = {line: index for index, line in enumerate(lines)}
        rows.sort(key=lambda row: order[row['line']])
        return ('mismatch' if any(row['issues'] for row in rows) else 'matched'), rows

    def _match_row(self, line, **values):
        name = line.product_id.display_name or line.name or self.env._('Tanpa nama')
        return {'line': line, 'name': name.split('\n')[0], 'issues': [], 'note': '', 'ordered': None, 'received': None,
                'order_price': None, 'uom': line.product_uom_id, **values}

    def _match_row_without_order(self, line):
        row = self._match_row(line)
        if line.is_downpayment and line.price_subtotal > 0:
            row['issues'].append(self.env._('Uang muka: barang belum diterima'))
        elif self.move_type in BILLS and line.price_subtotal > 0:
            row['issues'].append(self.env._('Baris ini tidak ada di order pembelian'))
        else:
            row['note'] = self.env._('Pengurang, tidak perlu dicocokkan')
        return row

    def _match_others(self, po_line):
        """Baris dokumen lain untuk baris order yang sama: (tagihan yang didahulukan, nota kredit).

        Bila dua tagihan memperebutkan barang yang sama, yang sudah dibayar didahulukan, lalu yang lebih dulu dibuat."""
        origin = self._origin
        others = po_line.invoice_lines.filtered(lambda l: l.move_id._origin != origin and l.move_id.state == 'posted')
        bills = others.filtered(lambda l: l.move_id.move_type in BILLS)
        if self.state == 'posted':
            def rank(move):
                return (move.payment_state not in SETTLED, move.id)
            bills = bills.filtered(lambda l: rank(l.move_id) < rank(origin))
        return bills, others.filtered(lambda l: l.move_id.move_type == 'in_refund')

    @staticmethod
    def _match_qty(lines, uom):
        return sum(l.product_uom_id._compute_quantity(l.quantity, uom, round=False) if l.product_uom_id and uom else l.quantity for l in lines)

    def _match_amount(self, lines, currency):
        """Nilai sebelum pajak dalam mata uang order."""
        return sum(l.price_subtotal if l.currency_id == currency else l.price_subtotal / (l.move_id._match_rate(currency) or 1.0) for l in lines)

    def _match_rate(self, currency):
        """Nilai 1 satuan `currency` dalam mata uang dokumen ini. Kurs yang diisi di tagihan didahulukan."""
        self.ensure_one()
        if currency == self.currency_id:
            return 1.0
        if currency == self.company_id.currency_id and self.invoice_currency_rate:
            return self.invoice_currency_rate
        date = self.invoice_date or self.date or fields.Date.context_today(self)
        return self.env['res.currency']._get_conversion_rate(currency, self.currency_id, self.company_id, date)

    @staticmethod
    def _match_unit_price(line, qty):
        """Harga satuan setelah diskon dan sebelum pajak."""
        if qty and line.tax_ids.filtered('price_include'):
            return line.price_subtotal / qty
        return line.price_unit * (1 - (line.discount or 0.0) / 100.0)

    def _match_accepted(self, po_line):
        """(jumlah yang boleh ditagih, keterangan, sebutan pembandingnya)."""
        ordered, received = po_line.product_qty, po_line.qty_received
        if po_line.order_id.state != 'purchase':
            return 0.0, self.env._('Order belum dikonfirmasi atau dibatalkan'), 'order'
        if po_line.product_id.purchase_method == 'purchase':
            return ordered, self.env._('Ditagih menurut order, tidak menunggu barang datang'), 'order'
        if po_line.qty_received_method != 'stock_moves' and not received:
            return ordered, self.env._('Jasa tanpa penerimaan, dibandingkan dengan order'), 'order'
        return received, '', 'received'

    def _match_bill_rows(self, po_line, lines):
        _ = self.env._
        po_uom, po_currency = po_line.uom_id, po_line.order_id.currency_id
        if po_line.is_downpayment:
            return [self._match_row_without_order(line) if line.price_subtotal <= 0
                    else self._match_row(line, issues=[_('Uang muka: barang belum diterima')]) for line in lines]
        qty_factor = 1 + self.company_id.match_qty_tolerance / 100.0
        price_tolerance = self.company_id.match_price_tolerance / 100.0
        accepted, note, basis = self._match_accepted(po_line)
        bills, refunds = self._match_others(po_line)
        po_price = self._match_unit_price(po_line, po_line.product_qty)
        rate = self._match_rate(po_currency)
        rounding = self.currency_id.rounding

        rows, too_high = [], False
        for line in lines:
            uom = line.product_uom_id or po_uom
            expected = po_uom._compute_price(po_price, uom) * rate if po_uom else po_price * rate
            price = self._match_unit_price(line, line.quantity)
            row = self._match_row(line, ordered=po_line.product_qty, received=po_line.qty_received, uom=po_uom, order_price=expected, note=note)
            # Selisih dinilai pada total baris, agar pembulatan harga satuan tidak dianggap beda harga.
            allowed = max(rounding * 1.01, abs(expected * line.quantity) * price_tolerance + rounding / 100)
            if (po_line.tax_ids | line.tax_ids).filtered('price_include') and po_line.product_qty:
                allowed += rounding * (1 + abs(self._match_qty(line, po_uom) / po_line.product_qty))
            gap = (price - expected) * line.quantity
            if abs(gap) > allowed:
                too_high = too_high or gap > 0
                percent = f' {self._match_number(abs(price / expected - 1) * 100, 1)}%' if expected else ''
                row['issues'].append((_('Harga lebih tinggi%s dari order', percent) if gap > 0 else _('Harga lebih rendah%s dari order', percent)))
                row['gap'] = gap
            rows.append(row)

        before = self._match_qty(bills, po_uom) - self._match_qty(refunds, po_uom)
        total = before + self._match_qty(lines, po_uom)
        excess = total - accepted
        too_many = po_uom.compare(total, accepted * qty_factor) > 0 if po_uom else total > accepted * qty_factor
        if refunds:
            # Nota kredit bisa mengurangi jumlah (barang diretur) atau hanya nilai (koreksi harga), jadi yang dinilai adalah nilai bersihnya.
            net = self._match_amount(bills | lines, po_currency) - self._match_amount(refunds, po_currency)
            limit = accepted * po_price * qty_factor * (1 + price_tolerance) + po_currency.rounding * (1 + len(bills | lines | refunds))
            if net <= limit:
                too_many = False
                for row in rows:
                    if row.get('gap', 0) > 0:
                        row['issues'] = []
                    row['note'] = _('Cocok setelah nota kredit')
            elif not too_many and not too_high:
                rows[0]['issues'].append(_('Nilai ditagih setelah nota kredit %(net)s, seharusnya paling banyak %(limit)s',
                                           net=formatLang(self.env, net, currency_obj=po_currency),
                                           limit=formatLang(self.env, accepted * po_price, currency_obj=po_currency)))
        if too_many:
            text = _('Lebih %(qty)s %(uom)s dari yang diterima') if basis == 'received' else _('Lebih %(qty)s %(uom)s dari order')
            text = text % {'qty': self._match_number(excess), 'uom': po_uom.name or ''}
            if po_uom.compare(before, 0) > 0:
                text += _(' (%s sudah ditagih di tagihan lain)', self._match_number(before))
            if basis == 'order' and po_line.order_id.state != 'purchase':
                text = note
            rows[0]['issues'].insert(0, text)
        return rows

    def _match_refund_rows(self, po_line, lines):
        """Nota kredit tidak pernah ditahan; hanya ditandai bila nilainya melebihi yang pernah ditagih."""
        currency = po_line.order_id.currency_id
        others = po_line.invoice_lines.filtered(lambda l: l.move_id._origin != self._origin and l.move_id.state == 'posted')
        billed = others.filtered(lambda l: l.move_id.move_type in BILLS)
        net = self._match_amount(billed, currency) - self._match_amount(others - billed, currency) - self._match_amount(lines, currency)
        rows = [self._match_row(line, ordered=po_line.product_qty, received=po_line.qty_received, uom=po_line.uom_id) for line in lines]
        if net < -currency.rounding * (1 + len(others | lines)):
            rows[0]['issues'].append(self.env._('Nota kredit melebihi nilai yang pernah ditagih untuk order ini'))
        return rows

    # ------------------------------------------------------------------ tampilan
    def _match_number(self, value, digits=None):
        digits = self.env['decimal.precision'].precision_get('Product Unit') if digits is None else digits
        text = formatLang(self.env, value, digits=digits)
        point = self.env['res.lang']._get_data(code=self.env.user.lang or 'en_US').decimal_point or '.'
        return text.rstrip('0').rstrip(point) if point in text else text

    def _match_table(self, rows):
        _ = self.env._
        body = Markup()
        for row in rows:
            line = row['line']

            def qty(value, uom):
                return '–' if value is None else f"{self._match_number(value)} {uom.name or ''}".strip()
            result = Markup('<br/>').join(row['issues']) if row['issues'] else (row['note'] or _('Cocok'))
            body += Markup('<tr><td>%s</td><td class="%s">%s</td><td class="text-end">%s</td><td class="text-end">%s</td>'
                           '<td class="text-end">%s</td><td class="text-end">%s</td><td class="text-end">%s</td></tr>') % (
                row['name'], 'text-danger fw-bold' if row['issues'] else 'text-muted', result, qty(row['ordered'], row['uom']), qty(row['received'], row['uom']), qty(line.quantity, line.product_uom_id),
                '–' if row['order_price'] is None else formatLang(self.env, row['order_price'], currency_obj=self.currency_id),
                formatLang(self.env, self._match_unit_price(line, line.quantity), currency_obj=self.currency_id))
        head = Markup().join(Markup('<th class="%s">%s</th>') % (css, title) for css, title in (
            ('', _('Barang')), ('', _('Hasil')), ('text-end', _('Dipesan')), ('text-end', _('Diterima')), ('text-end', _('Ditagih di sini')),
            ('text-end', _('Harga order')), ('text-end', _('Harga tagihan'))))
        return Markup('<div class="table-responsive"><table class="table table-sm mb-0"><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>') % (head, body)

    def _match_receipts(self):
        return self.invoice_line_ids.purchase_line_id.move_ids.picking_id.filtered(lambda p: p.state != 'cancel')

    def action_match_open_orders(self):
        return self._match_open(self.invoice_line_ids.purchase_line_id.order_id, self.env._('Order Pembelian'))

    def action_match_open_receipts(self):
        return self._match_open(self.sudo()._match_receipts(), self.env._('Penerimaan'))

    def _match_open(self, records, title):
        action = {'type': 'ir.actions.act_window', 'name': title, 'res_model': records._name}
        if len(records) == 1:
            return {**action, 'view_mode': 'form', 'views': [(False, 'form')], 'res_id': records.id}
        return {**action, 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': [('id', 'in', records.ids)]}

    # ------------------------------------------------------------------ penahanan pembayaran
    def _match_exception_granted(self):
        """Hook: benar bila pengecualian untuk isi tagihan saat ini sudah disetujui (lihat `clickerp_roles`)."""
        return False

    def _match_payment_open(self):
        """Hook: benar selama pembayaran tagihan ini masih bisa dicegah."""
        self.ensure_one()
        return self.payment_state in ('not_paid', 'partial', 'in_payment')

    def _match_is_held(self):
        self.ensure_one()
        company = self.company_id
        if self.move_type not in BILLS or self.state != 'posted' or company.match_policy != 'hold':
            return False
        held = self.match_state == 'mismatch' or (self.match_state == 'no_order' and company.match_hold_no_order)
        return held and not self._match_exception_granted()

    def _match_check_hold(self):
        """Panggil sebelum uang keluar; UserError bila ada tagihan yang ditahan."""
        held = self.sudo().filtered(lambda m: m._match_is_held())
        if held:
            names = '\n'.join(f"• {m.name}: {(m.match_issues or self.env._('tidak ada order pembelian')).splitlines()[0]}" for m in held)
            raise UserError(self.env._(
                'Pembayaran ditahan karena tagihan tidak cocok dengan order atau barang yang diterima:\n%s\n\n'
                'Koreksi tagihannya, tunggu barang diterima, atau klik “Minta Pengecualian” di tagihan tersebut.', names))

    def action_force_register_payment(self):
        self._match_check_hold()
        return super().action_force_register_payment()

    def js_assign_outstanding_line(self, line_id):
        # Memotong tagihan dengan nota kredit tetap boleh; memakai pembayaran atau uang muka tidak.
        if self.env['account.move.line'].browse(line_id).move_id.move_type != 'in_refund':
            self._match_check_hold()
        return super().js_assign_outstanding_line(line_id)
