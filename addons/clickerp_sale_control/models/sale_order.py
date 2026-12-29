"""Penahan termin, DP, dan MOQ. Draf selalu boleh disimpan; yang ditahan adalah mengirim dan mengonfirmasi.

Yang sudah terkirim tidak dinilai ulang terhadap standar baru: isinya terkunci dan sudah lolos saat dikirim.
Setelah pesanan dikonfirmasi, yang ditahan hanya termin yang lebih panjang atau DP yang lebih kecil. Jalan keluarnya “Ajukan Termin”."""
from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

from .control import APPROVER

SYNC_ORDER = {'partner_id', 'state', 'currency_id', 'pricelist_id', 'payment_term_id', 'prepayment_percent', 'prepayment_amount', 'order_line', 'fiscal_position_id'}
SYNC_LINE = {'product_id', 'product_uom_qty', 'product_uom_id', 'price_unit', 'discount', 'tax_ids'}


def _qty(value):
    return f'{value:.4f}'.rstrip('0').rstrip('.')


def _pct(value):
    return f'{value * 100:.2f}'.rstrip('0').rstrip('.') + '%'


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    exception_ids = fields.One2many('clickerp.sale.exception', 'order_id', 'Pengajuan Syarat Khusus', readonly=True)
    exception_count = fields.Integer('Jumlah Pengajuan Syarat', compute='_compute_exception_state', compute_sudo=True)
    exception_pending = fields.Boolean('Syarat Menunggu Keputusan', compute='_compute_exception_state', search='_search_exception_pending', compute_sudo=True)
    control_note = fields.Char(compute='_compute_control_note', compute_sudo=True)

    @api.depends('exception_ids.state')
    def _compute_exception_state(self):
        for order in self:
            order.exception_count = len(order.exception_ids)
            order.exception_pending = 'pending' in order.exception_ids.mapped('state')

    @api.model
    def _search_exception_pending(self, operator, value):
        if operator != 'in':
            return NotImplemented
        pending = self.env['clickerp.sale.exception'].sudo().search([('state', '=', 'pending')]).order_id.ids
        return [('id', 'in' if True in value else 'not in', pending)]

    @api.depends('state', 'partner_id', 'payment_term_id', 'prepayment_percent', 'currency_id', 'amount_total', 'exception_ids.state',
                 'order_line.product_id', 'order_line.product_uom_qty', 'order_line.product_uom_id')
    def _compute_control_note(self):
        for order in self:
            if order.state == 'sale':
                order.control_note = order.exception_pending and self.env._('Termin baru sedang menunggu keputusan. Pesanan masih memakai termin lama.')
            else:
                order.control_note = order._control_message() if order.state in ('draft', 'sent') else False

    # ------------------------------------------------------------------ terisi dari standar, supaya penawaran biasa tidak pernah tertahan
    @api.depends('partner_id')
    def _compute_payment_term_id(self):
        super()._compute_payment_term_id()
        for order in self.filtered(lambda o: o.partner_id and not o.payment_term_id):
            order.payment_term_id = self.env['clickerp.sale.control']._for(order.company_id or self.env.company).payment_term_id

    @api.depends('partner_id')
    def _compute_prepayment_percent(self):
        super()._compute_prepayment_percent()
        for order in self.filtered('partner_id'):
            standard = self.env['clickerp.sale.control']._standard(order.partner_id, order.company_id or self.env.company)
            if standard and float_compare(order._control_terms()[1], standard['dp'], precision_digits=4) < 0:
                order.prepayment_percent = standard['dp']

    # ------------------------------------------------------------------ menilai
    def _control_terms(self, term=None):
        """(hari terlama sampai lunas, bagian yang dibayar di muka) menurut termin dan DP penawaran ini, atau menurut `term` yang diminta."""
        self.ensure_one()
        Control, term = self.env['clickerp.sale.control'], self.payment_term_id if term is None else term
        dp = max(self.prepayment_percent, Control._term_upfront(term))
        return (0 if float_compare(dp, 1.0, precision_digits=4) >= 0 else Control._term_days(term)), dp

    def _control_guard(self, term=None):
        self.ensure_one()
        return self.env['clickerp.sale.control']._term_guard(self.payment_term_id if term is None else term, self._control_terms(term)[1])

    def _control_moq(self):
        """[(varian, minimum, diminta)] dalam satuan dasar; baris produk yang sama dijumlahkan."""
        self.ensure_one()
        totals = {}
        for line in self.order_line.filtered(lambda l: l._quote_price_checked()):
            product = line.product_id._origin or line.product_id
            totals[product] = totals.get(product, 0.0) + line.product_uom_id._compute_quantity(line.product_uom_qty, product.uom_id, round=False)
        return [(product, product.sudo().sale_moq, product.uom_id.round(qty)) for product, qty in totals.items()
                if product.sudo().sale_moq > 0 and product.uom_id.compare(qty, product.sudo().sale_moq) < 0]

    def _control_issues(self, approvals=None, term=None):
        """Yang masih perlu persetujuan: {'terms': {...} | None, 'moq': [...], 'overdue': hari | None, 'credit': bool, 'open': bool}. `approvals`: persetujuan yang ikut diperhitungkan.
        `term`: menilai termin yang diminta, bukan termin yang sedang dipakai."""
        self.ensure_one()
        if approvals is None:
            approvals = self.sudo().exception_ids.filtered(lambda e: e.state == 'approved')
        if self._quote_from_finished_work():
            return {'terms': None, 'moq': [], 'overdue': None, 'credit': False, 'open': False}
        terms, texts, overdue = None, [], None
        if self.partner_id:
            days, dp = self._control_terms(term)
            standard = self.env['clickerp.sale.control']._standard(self.partner_id, self.company_id or self.env.company)
            guard = self._control_guard(term)
            # Persetujuan yang lebih baru menggantikan yang lama, juga bila lebih ketat.
            agreed = approvals.filtered(lambda e: e.terms_needed or e.terms_set).sorted('id')[-1:]
            covered = bool(agreed) and agreed._covers_terms(self, days, dp, guard)
            if self.state == 'sale' and agreed.terms_set and not covered:
                # Setelah dikonfirmasi, yang ditetapkan penyetuju mengikat walau standarnya lebih longgar.
                texts.append(self.env._('penyetuju menetapkan %s', agreed._agreed_text()))
            elif standard and not covered:
                if days > standard['days']:
                    texts.append(self.env._('pelunasan %(a)s hari, standarnya %(b)s', a=days, b=self.env._('%s hari', standard['days']) if standard['days'] else self.env._('tunai')))
                if float_compare(dp, standard['dp'], precision_digits=4) < 0:
                    texts.append(self.env._('DP %(a)s, standarnya %(b)s', a=_pct(dp), b=_pct(standard['dp'])))
                if not texts and self.env['clickerp.sale.control']._guard_weaker(guard, standard['guard']):
                    texts.append(self.env._('lunas sebelum barang dikirim %(a)s, standarnya %(b)s', a=_pct(guard[0]), b=_pct(standard['guard'][0]))
                                 if float_compare(guard[0], standard['guard'][0], precision_digits=4) < 0 else self.env._('pengirimannya tidak ditahan sampai lunas, padahal itu standarnya'))
            terms = {'days': days, 'dp': dp, 'standard': standard, 'texts': texts}
        moq = [(product, min([minimum, *approvals._agreed_minimum(self, product)]), qty) for product, minimum, qty in self._control_moq()
               if not any(e._covers_moq(self, product, qty) for e in approvals)]
        # Pesanan yang sudah dikonfirmasi tidak ditahan karena tunggakan atau batas kredit; yang ditahan penawaran berikutnya.
        company, Control = self.company_id or self.env.company, self.env['clickerp.sale.control']
        if self.state != 'sale' and not any(e._covers_overdue(self) for e in approvals) and Control._overdue(self.partner_id, company):
            overdue = Control._for(company).overdue_days
        credit = self.state != 'sale' and not any(e._covers_credit(self) for e in approvals) and Control._over_credit(self)
        return {'terms': terms, 'moq': moq, 'overdue': overdue, 'credit': credit, 'open': bool(texts or moq or overdue is not None or credit)}

    def _control_texts(self, issues):
        texts = list((issues['terms'] or {}).get('texts') or [])
        if issues['overdue'] is not None:   # nilainya hanya untuk penyetuju
            texts.append(self.env._('pelanggan punya tagihan yang lewat jatuh tempo lebih dari %s hari', issues['overdue']))
        if issues['credit']:
            texts.append(self.env._('piutang pelanggan melewati batas kreditnya'))
        return texts + [self.env._('%(p)s minimum %(m)s %(u)s, diminta %(q)s %(u)s', p=product.display_name, m=_qty(minimum), q=_qty(qty), u=product.uom_id.name)
                        for product, minimum, qty in issues['moq']]

    def _control_message(self):
        self.ensure_one()
        if self.state == 'sent' and self._quote_sent_version():
            return False   # sudah lolos saat dikirim
        issues = self._control_issues()
        if not issues['open']:
            return False
        text = '; '.join(self._control_texts(issues))
        if self.sudo().exception_pending:
            return self.env._('Menunggu persetujuan: %s.', text)
        if (issues['overdue'] is not None or issues['credit']) and not issues['moq'] and not (issues['terms'] or {}).get('texts'):   # yang menolong pembayaran pelanggan
            return self.env._('Perlu persetujuan: %s. Penawaran dapat dikirim setelah tagihannya dibayar, atau klik “Ajukan Persetujuan”.', text)
        return self.env._('Perlu persetujuan: %s. Klik “Ajukan Persetujuan”, atau sesuaikan isinya, sebelum penawaran dikirim atau dikonfirmasi.', text)

    def _quote_hold_message(self):
        return ' '.join(filter(None, (super()._quote_hold_message(), self._control_message()))) or False

    # ------------------------------------------------------------------ setelah dikonfirmasi
    def _confirmed_fields(self):
        return super()._confirmed_fields() | {'payment_term_id', 'prepayment_percent', 'prepayment_amount'}

    def _confirmed_state(self):
        return {**super()._confirmed_state(), 'terms': (*self._control_terms(), self._control_guard()), 'moq': {product: qty for product, _minimum, qty in self._agreed_minimums()}}

    def _riskier_terms(self, old, term=None):
        """Termin sekarang (atau `term`) lebih berisiko daripada `old` = (hari, DP, penjaga) dan melampaui standar atau yang ditetapkan penyetuju:
        uraiannya; kosong bila tidak."""
        days, dp = self._control_terms(term)
        if days <= old[0] and float_compare(dp, old[1], precision_digits=4) >= 0 and not self.env['clickerp.sale.control']._guard_weaker(self._control_guard(term), old[2]):
            return []
        return (self._control_issues(term=term)['terms'] or {}).get('texts') or []

    def _confirmed_hold_message(self, before):
        texts = self._riskier_terms(before['terms'])
        text = texts and self.env._('Perlu persetujuan: %s. Pesanan ini sudah dikonfirmasi, jadi terminnya hanya dapat dilonggarkan lewat “Ajukan Termin”.', '; '.join(texts))
        return ' '.join(filter(None, (super()._confirmed_hold_message(before), text, self._agreed_minimum_message(before['moq'])))) or False

    def _agreed_minimums(self):
        """[(produk, minimum yang disetujui, jumlah sekarang)] dalam satuan dasar, untuk barang yang boleh di bawah minimum lewat persetujuan."""
        self.ensure_one()
        agreed = {}
        for row in self.sudo().exception_ids.filtered(lambda e: e.state == 'approved').sorted('id').line_ids:
            agreed[row.product_id] = row.ok_minimum
        qty = {product: sum(line.product_uom_id._compute_quantity(line.product_uom_qty, product.uom_id, round=False) for line in self.order_line if line.product_id == product and not line.display_type)
               for product in agreed}
        return [(product, minimum, qty[product]) for product, minimum in agreed.items()]

    def _agreed_minimum_message(self, before):
        """Jumlah yang disetujui tetap mengikat setelah dikonfirmasi. Penyetuju sendiri boleh mengubahnya langsung."""
        if self.env.user.has_group(APPROVER):
            return False
        low = [(product, minimum) for product, minimum, qty in self._agreed_minimums()
               if product.uom_id.compare(qty, minimum) < 0 and product.uom_id.compare(qty, before.get(product, qty)) < 0 and product.uom_id.compare(qty, product.sudo().sale_moq) < 0]
        return low and self.env._('Jumlah yang disetujui: %s. Minta penyetuju Kendali Penjualan mengubahnya bila memang harus kurang.', '; '.join(
            self.env._('%(p)s minimal %(m)s %(u)s', p=product.name, m=_qty(minimum), u=product.uom_id.name) for product, minimum in low)) or False

    def _quote_portal_blocker(self, revision=None):
        """Pelanggan dapat mengubah jumlah produk opsional; jumlahnya tetap harus memenuhi minimum."""
        blocker = super()._quote_portal_blocker(revision)
        if blocker or self.state != 'sent':
            return blocker
        version = self._quote_sent_version()
        sent = {line.source_id: line.qty for line in version.line_ids}
        reduced = self.order_line.filtered(lambda l: l.product_id and l.product_uom_qty < sent.get(l.id, 0.0)).product_id
        added = self.order_line.filtered(lambda l: l.product_id and l.product_uom_qty > 0 and not sent.get(l.id)).product_id
        texts = [self.env._('%(p)s minimum %(m)s %(u)s', p=product.name, m=_qty(minimum), u=product.uom_id.name)
                 for product, minimum, _qty_asked in self._control_issues()['moq'] if product in reduced | added]
        return self.env._('Jumlah produk di bawah minimum pesanan: %s. Sesuaikan jumlahnya, atau hubungi salesperson Anda.', '; '.join(texts)) if texts else False

    # ------------------------------------------------------------------ persetujuan gugur bila isinya lebih berisiko
    def write(self, vals):
        if not SYNC_ORDER & set(vals):
            return super().write(vals)
        # Baris diperiksa sekali setelah semuanya tersimpan, bukan di tengah penyimpanan.
        result = super(SaleOrder, self.with_context(sale_control_defer=True)).write(vals)
        self._sync_exceptions()
        return result

    def _sync_exceptions(self):
        if self.env.context.get('sale_control_defer') or not self.ids:
            return
        active = self.env['clickerp.sale.exception'].sudo().search([
            ('order_id', 'in', self.ids), '|', ('state', '=', 'pending'), '&', ('state', '=', 'approved'), ('order_id.state', 'in', ('draft', 'cancel'))])
        for request in active:
            if request._outdated():
                request._invalidate()

    # ------------------------------------------------------------------ tombol
    def _exception_blocker(self):
        """Alasan pengajuan belum dapat dibuat sekarang; False bila boleh."""
        self.ensure_one()
        if self.state not in ('draft', 'sale'):
            return self.env._('Persetujuan diajukan dari penawaran draf. Klik “Buat Revisi” dulu bila penawarannya sudah terkirim.')
        if self.state == 'sale' and self.locked:
            return self.env._('Pesanan ini terkunci. Buka kuncinya dulu, lalu ajukan terminnya.')
        if self.sudo().exception_pending:
            return self.env._('Pengajuan untuk penawaran ini masih menunggu keputusan. Tarik dulu bila ingin mengubahnya.')
        return False

    def _terms_to_request(self):
        """Syarat yang menahan draf ini dan belum diajukan, dalam bentuk `_control_issues`; False bila tidak ada."""
        self.ensure_one()
        issues = self.state == 'draft' and not self.sudo().exception_pending and self._control_issues()
        return issues if issues and issues['open'] else False

    def action_request_exception(self):
        self.ensure_one()
        self.check_access('write')
        blocker = self._exception_blocker()
        if blocker:
            raise UserError(blocker)
        if self._terms_to_request() and self._quote_held_lines() and not self._discount_blocker():     # harganya juga tertahan: satu jendela untuk keduanya
            return {**self.action_request_discount(), 'name': self.env._('Ajukan Persetujuan')}
        wizard = self.env['clickerp.sale.exception.wizard'].create({'order_id': self.id})
        title = self.env._('Ajukan Termin') if self.state == 'sale' else self.env._('Ajukan Persetujuan')
        return {'type': 'ir.actions.act_window', 'name': title, 'res_model': wizard._name, 'res_id': wizard.id,
                'view_mode': 'form', 'target': 'new'}

    def action_view_exceptions(self):
        self.ensure_one()
        action = {**self.env['ir.actions.act_window']._for_xml_id('clickerp_sale_control.action_exception'), 'domain': [('order_id', '=', self.id)], 'context': {}}
        requests = self.exception_ids
        if len(requests) == 1:
            action.update(view_mode='form', views=[(False, 'form')], res_id=requests.id)
        return action


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.order_id._sync_exceptions()
        return lines

    def write(self, vals):
        result = super().write(vals)
        if SYNC_LINE & set(vals):
            self.order_id._sync_exceptions()
        return result

    def unlink(self):
        orders = self.order_id
        result = super().unlink()
        orders.exists()._sync_exceptions()
        return result
