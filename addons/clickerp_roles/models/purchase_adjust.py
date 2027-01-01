"""Penyetuju membetulkan order pembelian dari permintaannya: jumlah, harga, tanggal tiba, atau mengeluarkan barang. Untuk kenaikan: nilai tertingginya.

Pemasok, mata uang, dan barangnya tidak bisa diganti dari sini."""
from odoo import models
from odoo.exceptions import UserError
from odoo.tools import float_compare


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def _approval_adjust_items(self, content):
        if self.state == 'purchase':    # Ajukan Kenaikan
            return [{'kind': 'amount', 'name': self.env._('Naik Sampai'), 'currency_id': self.currency_id.id, 'asked_amount': amount, 'ok_amount': amount}
                    for amount in content['totals'].values()]
        rows = []
        for sequence, line in enumerate(self.order_line.filtered('product_id'), start=1):
            row = {'qty': line.product_qty, 'price': line.price_unit, 'date': line.date_planned.date() if line.date_planned else False}
            rows.append({'kind': 'line', 'sequence': sequence, 'name': line.product_id.display_name, 'source_id': line.id, 'uom_id': line.uom_id.id,
                         'currency_id': self.currency_id.id, 'discount': line.discount, 'hint': line._approval_promised(),
                         **{f'{side}_{name}': value for side in ('asked', 'ok') for name, value in row.items()}})
        return rows

    def _approval_adjust_apply(self, request):
        order, _ = self.sudo(), self.env._
        if order.state == 'purchase':
            return
        lines = {line.id: line for line in order.order_line}
        for item in request.item_ids.filtered(lambda i: i._terms() != i._asked_terms()):
            line = lines.get(item.source_id)
            same = line and line.uom_id == item.uom_id and not float_compare(line.product_qty, item.asked_qty, precision_digits=4) \
                and not float_compare(line.price_unit, item.asked_price, precision_digits=4) and (line.date_planned.date() if line.date_planned else False) == item.asked_date
            if not same:
                raise UserError(_('%(item)s di %(order)s sudah diubah sejak diajukan, jadi perubahan Anda tidak bisa diterapkan. Tolak permintaan ini supaya diajukan lagi dengan isi terbaru.',
                                  item=item.name, order=order.name))
            if not item.ok_qty:
                line.unlink()
                continue
            vals = {'product_qty': item.ok_qty, 'price_unit': item.ok_price}
            if item.ok_date and item.ok_date != item.asked_date:
                vals['date_planned'] = line.date_planned + (item.ok_date - item.asked_date) if line.date_planned and item.asked_date else item.ok_date
            line.write(vals)
        if not order.order_line.filtered('product_id'):
            raise UserError(_('Semua barangnya Anda keluarkan. Untuk membatalkan pembelian ini, klik “Tolak”.'))
        if order.state == 'sent':
            order.message_post(body=_('Isinya berubah sesudah permintaan penawarannya dikirim. Kirim lagi ke pemasok supaya ia memegang versi yang disetujui.'),
                               partner_ids=request.request_owner_id.partner_id.ids)

    def _approval_adjust_content(self, request, content):
        item = request.item_ids.filtered(lambda i: i.kind == 'amount')[:1]
        if not item:
            return super()._approval_adjust_content(request, content)
        old = request.record_snapshot       # kenaikan: yang disetujui nilai tertingginya, barangnya tidak dibatasi
        return {**old, 'totals': {key: item.ok_amount for key in old['totals']}}

    def _approval_adjust_amount(self, request, gate):
        item = request.item_ids.filtered(lambda i: i.kind == 'amount')[:1]
        if not item:
            return super()._approval_adjust_amount(request, gate)
        company = self._approval_company()
        return item.currency_id._convert(item.ok_amount, company.currency_id, company, self._approval_date())


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    def _approval_promised(self):
        """Pesanan pelanggan yang menunggu barang ini, supaya penyetuju tahu akibatnya bila jumlahnya dikurangi."""
        self.ensure_one()
        orders = self.move_dest_ids.sale_line_id.order_id | self.sale_line_id.order_id
        return self.env._('Ditunggu %s', ', '.join(orders.mapped('name')[:3])) if orders else False
