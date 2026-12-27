"""Batas persetujuan tetap berlaku setelah order pembelian dikonfirmasi.

Nilai yang naik, barang baru, dan mata uang lain dibandingkan dengan isi sebelum disimpan. Bila gerbangnya menuntut persetujuan dan
belum ada yang mencakup isi baru itu, perubahannya ditolak dan pesannya membuka “Ajukan Kenaikan”. Penurunan dan catatan tetap bebas."""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import RedirectWarning, UserError
from odoo.tools import formatLang

from odoo.addons.clickerp_pi_core.models.util import INTERNAL

WAITING = ('new', 'pending')


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    approval_can_raise = fields.Boolean(compute='_compute_approval_can_raise', help='Kenaikan nilai order terkonfirmasi ini bisa diajukan.')

    @api.depends('state', 'invoice_status')
    def _compute_approval_can_raise(self):
        for order in self:
            saved = order._origin   # selagi diubah di layar, pengajuannya tetap dibaca dari order yang tersimpan
            order.approval_can_raise = bool(saved) and order.state == 'purchase' and order.invoice_status != 'invoiced' \
                and bool(saved._approval_gate()) and saved._approval_requests()[:1].state not in WAITING

    # ------------------------------------------------------------------ penjaga
    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        if not self.env.su:
            orders.filtered(lambda order: order.state == 'purchase')._approval_check()
        return orders

    def write(self, vals):
        # Mengisi status langsung (impor, panggilan dari luar) tidak lewat `button_confirm`.
        confirming = self.filtered(lambda order: order.state != 'purchase') if vals.get('state') == 'purchase' and not self.env.su else self.browse()
        before = self._approval_before()
        # Baris diperiksa sekali setelah semuanya tersimpan, bukan di tengah penyimpanan.
        result = super(PurchaseOrder, self.with_context(purchase_raise=INTERNAL) if before else self).write(vals)
        confirming._approval_check()
        self._approval_check_raise(before)
        return result

    def _approval_before(self):
        """{order: isinya sekarang} untuk order terkonfirmasi yang akan diubah pengguna. Kode sistem (`sudo`) tidak diperiksa."""
        if self.env.su or self.env.context.get('purchase_raise') is INTERNAL:
            return {}
        return {order: order.sudo()._approval_content() for order in self if order.state == 'purchase' and order._approval_gate()}

    def _approval_covers(self, content):
        """Salah satu persetujuan order ini sudah mencakup `content`."""
        return any(request.state == 'approved' and request.record_snapshot and not self._approval_diff(request.record_snapshot, content)
                   for request in self._approval_requests())

    def _approval_check_raise(self, before):
        _ = self.env._
        for order, old in before.items():
            if order.state != 'purchase':   # dibatalkan atau dijadikan draf lagi: diperiksa saat dikonfirmasi ulang
                continue
            new = order.sudo()._approval_content()
            changes = order._approval_diff(old, new)
            if not changes or not order.sudo()._approval_required() or order._approval_covers(new):
                continue
            text = _('%(o)s sudah dikonfirmasi, jadi perubahan ini perlu disetujui dulu: %(c)s.', o=order.name, c='; '.join(changes))
            text = ' '.join(filter(None, [text, order._approval_reason()]))
            if new['partner'] != old['partner'] or set(new['totals']) != set(old['totals']):
                raise UserError(_('%s Pemasok dan mata uang hanya bisa diganti dengan membatalkan order ini, lalu membuat order baru.', text))
            if order._approval_requests()[:1].state in WAITING:
                raise UserError(_('%s Pengajuan untuk order ini masih menunggu keputusan. Buang perubahan ini dulu, lalu ubah lagi setelah disetujui.', text))
            raise RedirectWarning(
                _('%s Klik “Ajukan Kenaikan”. Setelah disetujui, simpan lagi perubahannya.', text),
                self.env.ref('clickerp_roles.action_purchase_raise').id, _('Ajukan Kenaikan'),
                {'default_order_id': order.id, 'default_new_amount': order._raise_amount()})

    def _raise_amount(self):
        """Nilai order dalam mata uangnya sendiri, menurut kolom yang dinilai gerbang."""
        self.ensure_one()
        order = self.sudo()
        return sum(amount for amount, _currency in order._approval_parts(order._approval_gate())) or order.amount_total


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    @api.model_create_multi
    def create(self, vals_list):
        default = self.env.context.get('default_order_id')
        orders = self.env['purchase.order'].browse({vals.get('order_id', default) for vals in vals_list} - {False, None})
        before = orders._approval_before()
        lines = super().create(vals_list)
        orders._approval_check_raise(before)
        return lines

    def write(self, vals):
        orders = self.order_id | self.env['purchase.order'].browse(vals.get('order_id') or [])
        before = orders._approval_before()
        result = super().write(vals)
        orders._approval_check_raise(before)
        return result


class PurchaseRaise(models.TransientModel):
    _name = 'clickerp.purchase.raise'
    _description = 'Ajukan Kenaikan Nilai Order'

    order_id = fields.Many2one('purchase.order', 'Order Pembelian', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='order_id.currency_id')
    current_amount = fields.Monetary('Nilai Sekarang', compute='_compute_current_amount')
    new_amount = fields.Monetary('Naik Sampai', required=True, help='Nilai tertinggi yang diminta. Setelah disetujui, order boleh diubah sampai nilai ini.')
    reason = fields.Char('Alasan', required=True)

    @api.depends('order_id')
    def _compute_current_amount(self):
        for wizard in self:
            wizard.current_amount = wizard.order_id._raise_amount() if wizard.order_id else 0.0

    def action_send(self):
        self.ensure_one()
        _, order = self.env._, self.order_id
        order.check_access('write')
        gate = order._approval_gate()
        if order.state != 'purchase' or not gate:
            raise UserError(_('Kenaikan diajukan untuk order yang sudah dikonfirmasi dan punya batas persetujuan. Order lain bisa langsung diubah.'))
        if order._approval_requests()[:1].state in WAITING:
            raise UserError(_('Pengajuan untuk order ini masih menunggu keputusan.'))
        if self.currency_id.compare_amounts(self.new_amount, self.current_amount) < 0:
            raise UserError(_('Nilai yang diminta lebih kecil dari nilai sekarang. Nilai order boleh diturunkan tanpa persetujuan.'))
        company, currency = order._approval_company(), self.currency_id
        amount = currency._convert(self.new_amount, company.currency_id, company, order._approval_date())
        if amount < gate.min_amount and not order.sudo()._approval_unrated(gate) and not order.sudo()._approval_window(gate, amount)[0]:
            raise UserError(_('Nilai ini masih di bawah batas, jadi tidak memerlukan persetujuan. Langsung ubah ordernya.'))
        content = order.sudo()._approval_content()
        # Penyetuju menilai nilai tertinggi beserta alasannya, jadi barang di dalamnya tidak dibatasi lagi.
        content.update(totals={key: self.new_amount for key in content['totals']}, items=None)
        money = lambda value: formatLang(self.env, value, currency_obj=currency)
        text = _('Order ini sudah dikonfirmasi senilai %(a)s. Diminta naik sampai %(b)s. Alasan: %(r)s',
                 a=money(self.current_amount), b=money(self.new_amount), r=self.reason)
        order._approval_send(gate, content, amount, Markup('<br/>').join(filter(None, [text, order._approval_window_text(gate, amount)])))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'message': _('Kenaikan %s sudah diajukan. Ubah ordernya setelah disetujui.', order.name),
            'next': {'type': 'ir.actions.act_window_close'}}}
