"""Order ke pemasok yang sama dalam beberapa hari dinilai sebagai satu pembelian.

Tanpa ini, satu pembelian besar bisa dipecah menjadi beberapa order kecil yang masing-masing di bawah batas persetujuan.
Order yang sudah dilihat penyetuju tidak dihitung lagi, baik yang disetujui sendiri maupun yang disebut di permintaan order lain."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import format_date, formatLang


class ApprovalGate(models.Model):
    _inherit = 'clickerp.approval.gate'

    window_days = fields.Integer('Gabungkan Order (hari)', default=0,
                                 help='Khusus Order Pembelian. Order ke pemasok yang sama yang dikonfirmasi dalam sekian hari dijumlahkan sebelum '
                                      'dibandingkan dengan Nominal Minimum. 0 = tiap order dinilai sendiri.')
    is_purchase = fields.Boolean(compute='_compute_is_purchase')

    def _history_fields(self):
        return super()._history_fields() + ['window_days']

    @api.depends('model_id')
    def _compute_is_purchase(self):
        for gate in self:
            gate.is_purchase = gate.model_id.model == 'purchase.order'

    @api.constrains('window_days', 'model_id')
    def _check_window_days(self):
        for gate in self:
            if gate.window_days < 0 or (gate.window_days and not gate.is_purchase):
                raise ValidationError(self.env._('Gabungkan Order hanya untuk Order Pembelian, dan harinya tidak boleh negatif.'))


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def _approval_nearby(self, gate):
        """Order terkonfirmasi ke pemasok yang sama di sekitar tanggal order ini, yang sendirian di bawah batas dan belum dilihat penyetuju."""
        self.ensure_one()
        if not gate.window_days or not self.partner_id:
            return self.browse()
        day = self.date_approve if self.state == 'purchase' and self.date_approve else fields.Datetime.now()
        reach = timedelta(days=gate.window_days)
        orders = self.sudo().search([
            ('id', '!=', self._origin.id), ('partner_id', 'child_of', self.partner_id.commercial_partner_id.id), ('company_id', '=', self.company_id.id),
            ('state', '=', 'purchase'), ('date_approve', '>=', day - reach), ('date_approve', '<=', day + reach)], order='date_approve, id')
        # Yang sendirian mencapai batas sudah dinilai saat dikonfirmasi, atau dikonfirmasi sebelum gerbangnya dinyalakan.
        orders = orders.filtered(lambda order: order._approval_amount(gate) < gate.min_amount)
        if not orders:
            return orders
        # Permintaan yang menyebut suatu order selalu dibuat setelah order itu dikonfirmasi.
        requests = self.env['clickerp.approval.request'].sudo().search([
            ('res_model', '=', self._name), ('state', '=', 'approved'), ('create_date', '>=', day - reach)])
        mentioned = [(request.record_snapshot or {}).get('nearby') or {} for request in requests]
        compare = self._approval_company().currency_id.compare_amounts

        def seen(order):
            """Nilainya sekarang masih tercakup persetujuan. Yang dinaikkan sesudahnya dihitung lagi."""
            amount = order._approval_amount(gate)
            return any(str(order.id) in row and compare(amount, row[str(order.id)]) <= 0 for row in mentioned) \
                or order._approval_covers(order._approval_content())
        return orders.filtered(lambda order: not seen(order))

    def _approval_window(self, gate, amount=None):
        """(order lain, nilai gabungan) bila gabungannya mencapai batas sedangkan order ini sendiri tidak; selain itu (kosong, 0)."""
        self.ensure_one()
        own = self._approval_amount(gate) if amount is None else amount
        if not gate or not gate.window_days or own >= gate.min_amount or not own:
            return self.browse(), 0.0
        others = self._approval_nearby(gate)
        total = own + sum(order._approval_amount(gate) for order in others)
        return (others, total) if others and total >= gate.min_amount else (self.browse(), 0.0)

    def _approval_required(self):
        return super()._approval_required() or bool(self._approval_window(self._approval_gate())[0])

    def _approval_send(self, gate, content, amount, reason=False):
        others = self.sudo()._approval_window(gate, amount)[0]
        if others:   # dicatat supaya order yang disebut tidak perlu dinilai lagi
            content = {**content, 'nearby': {str(order.id): order._approval_amount(gate) for order in others}}
        return super()._approval_send(gate, content, amount, reason)

    def _approval_reason(self):
        return ' '.join(filter(None, [super()._approval_reason(), self._approval_window_text(self._approval_gate())])) or False

    def _approval_window_text(self, gate, amount=None):
        """Order lain yang digabung, nilai gabungannya, dan batasnya. Kosong bila tidak ada yang digabung."""
        others, total = self._approval_window(gate, amount)
        if not others:
            return ''
        currency = self._approval_company().currency_id
        money = lambda value: formatLang(self.env, value, currency_obj=currency)
        names = ', '.join(f'{order.name} ({format_date(self.env, order.date_approve)}, {money(order._approval_amount(gate))})' for order in others)
        return self.env._('Digabung dengan order lain ke pemasok yang sama dalam %(d)s hari, nilainya %(t)s dan mencapai batas %(m)s: %(n)s.',
                          d=gate.window_days, t=money(total), m=money(gate.min_amount), n=names)
