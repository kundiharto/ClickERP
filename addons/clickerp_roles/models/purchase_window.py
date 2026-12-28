"""Transaksi ke penerima yang sama dalam beberapa hari dinilai sebagai satu transaksi: order pembelian, dan pembayaran keluar bila modulnya memakainya.

Tanpa ini, satu pembelian besar bisa dipecah menjadi beberapa order kecil yang masing-masing di bawah batas persetujuan.
Yang sudah dilihat penyetuju tidak dihitung lagi, baik yang disetujui sendiri maupun yang disebut di permintaan lain."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import format_date, formatLang


class ApprovalGate(models.Model):
    _inherit = 'clickerp.approval.gate'

    window_days = fields.Integer('Gabungkan (hari)', default=0,
                                 help='Transaksi ke penerima yang sama dalam sekian hari dijumlahkan sebelum dibandingkan dengan Nominal Minimum, '
                                      'supaya tidak bisa dipecah. 0 = dinilai sendiri-sendiri.')
    has_window = fields.Boolean(compute='_compute_has_window')

    def _history_fields(self):
        return super()._history_fields() + ['window_days']

    @api.depends('model_id')
    def _compute_has_window(self):
        for gate in self:
            gate.has_window = gate.model_id.model in self.env and hasattr(self.env[gate.model_id.model], '_approval_nearby')

    @api.constrains('window_days', 'model_id')
    def _check_window_days(self):
        for gate in self:
            if gate.window_days < 0 or (gate.window_days and not gate.has_window):
                raise ValidationError(self.env._('Gabungkan (hari) tidak berlaku untuk transaksi ini, atau harinya negatif.'))


class ApprovalWindow(models.AbstractModel):
    """Mixin persetujuan yang ikut menghitung transaksi lain ke penerima yang sama."""
    _name = 'clickerp.approval.window'
    _description = 'Mixin Persetujuan dengan Nilai Gabungan'
    _inherit = ['clickerp.approval.mixin']

    # ------------------------------------------------------------------ diisi pemakainya
    def _window_day(self):
        """Waktu transaksi ini dijalankan; sekarang bila belum."""
        raise NotImplementedError

    def _window_domain(self, start, end):
        """Transaksi sejenis yang sudah dijalankan di antara dua waktu itu."""
        raise NotImplementedError

    def _window_partner_domain(self):
        return [('partner_id', 'child_of', self.partner_id.commercial_partner_id.id)] if self.partner_id else []

    def _window_text(self, days, total, limit, names):
        raise NotImplementedError

    # ------------------------------------------------------------------ menghitung
    def _approval_covers(self, content):
        """Salah satu persetujuan transaksi ini sudah mencakup `content`."""
        return any(request.state == 'approved' and request.record_snapshot and not self._approval_diff(request.record_snapshot, content)
                   for request in self._approval_requests())

    def _approval_nearby(self, gate):
        """Transaksi ke penerima yang sama di sekitar tanggal ini, yang sendirian di bawah batas dan belum dilihat penyetuju."""
        self.ensure_one()
        if not gate.window_days or not self._window_partner_domain():
            return self.browse()
        day, reach = self._window_day(), timedelta(days=gate.window_days)
        orders = self.sudo().search([
            ('id', '!=', self._origin.id), *self._window_partner_domain(), ('company_id', '=', self.company_id.id),
            *self._window_domain(day - reach, day + reach)], order='id').sorted(lambda order: (order._window_day(), order.id))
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
        names = ', '.join(f'{order.display_name} ({format_date(self.env, order._window_day())}, {money(order._approval_amount(gate))})' for order in others)
        return self._window_text(gate.window_days, money(total), money(gate.min_amount), names)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def _window_day(self):
        return self.date_approve if self.state == 'purchase' and self.date_approve else fields.Datetime.now()

    def _window_domain(self, start, end):
        return [('state', '=', 'purchase'), ('date_approve', '>=', start), ('date_approve', '<=', end)]

    def _window_text(self, days, total, limit, names):
        return self.env._('Digabung dengan order lain ke pemasok yang sama dalam %(d)s hari, nilainya %(t)s dan mencapai batas %(m)s: %(n)s.', d=days, t=total, m=limit, n=names)
