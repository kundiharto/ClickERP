"""Barang yang datang melebihi pesanan: petugas memilih sebelum stok bertambah, dan Pembelian diberi tahu.

Pembandingnya order pembelian, bukan Permintaan di transfernya, karena Permintaan bisa diubah dan barang tambahan tidak punya Permintaan. Barang kit
dibandingkan dengan Permintaan, sebab yang datang komponennya. Retur, penggantinya, transfer internal, dan penerimaan tanpa order tidak diperiksa.

Keputusan "Terima Semuanya" disimpan di transfernya bersama jumlahnya. Jendela lain sesudahnya (backorder, barang gagal pemeriksaan) tidak menanyakannya
lagi, tetapi jumlah yang bertambah setelah itu ditanyakan ulang."""
import json

from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_repr


class ResCompany(models.Model):
    _inherit = 'res.company'

    receipt_qty_tolerance = fields.Float('Toleransi Penerimaan (%)', digits=(5, 2))

    @api.constrains('receipt_qty_tolerance')
    def _check_receipt_tolerance(self):
        for company in self:
            if not 0 <= company.receipt_qty_tolerance <= 100:
                raise ValidationError(self.env._('Isi toleransi penerimaan antara 0 dan 100 persen.'))


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    receipt_qty_tolerance = fields.Float(
        related='company_id.receipt_qty_tolerance', readonly=False,
        help='Kelebihan yang boleh diterima tanpa ditanya, dalam persen dari jumlah yang dipesan. 0 = setiap kelebihan ditanyakan.')


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    over_receipt_reason = fields.Text('Alasan Menerima Lebih', copy=False, readonly=True)
    over_receipt_accepted = fields.Char(copy=False, readonly=True)     # {id barang: jumlah yang sudah disetujui diterima}

    def _over_receipts(self):
        """Barang yang akan masuk melebihi order di atas toleransi: [{picking, product, ordered, before, now, left, lines, orders}], jumlah dalam satuan barangnya.

        sudo: Staf Gudang belum tentu boleh membuka order pembelian. Yang dipakai hanya jumlah yang dipesan."""
        found, taken = [], {}
        for picking in self.sudo().filtered(lambda p: p.picking_type_code == 'incoming' and not p.return_id and p.state not in ('done', 'cancel')):
            orders = picking.move_ids.purchase_line_id.order_id
            if not orders:
                continue
            some_picked = any(picking.move_ids.mapped('picked'))     # bila ada yang dicentang, hanya itu yang masuk
            moves = picking.move_ids.filtered(lambda m: m.state not in ('done', 'cancel') and not m.origin_returned_move_id)
            for product, group in moves.grouped('product_id').items():
                uom = product.uom_id
                lines = group.move_line_ids.filtered(lambda l: l.picked or not some_picked)
                now = sum(lines.mapped('quantity_product_uom'))
                if uom.compare(now, 0) <= 0:
                    continue
                if group.purchase_line_id.product_id - product:
                    ordered, before = sum(group.mapped('product_qty')), 0.0
                else:
                    po_lines = orders.order_line.filtered(lambda l: l.product_id == product)
                    ordered = sum(l.uom_id._compute_quantity(l.product_qty, uom) for l in po_lines)
                    before = sum(l.uom_id._compute_quantity(l.qty_received, uom) for l in po_lines) + taken.get((orders, product), 0.0)
                    taken[orders, product] = taken.get((orders, product), 0.0) + now
                if uom.compare(now, max(ordered * (1 + picking.company_id.receipt_qty_tolerance / 100) - before, 0)) > 0:
                    found.append({'picking': picking, 'product': product, 'ordered': ordered, 'before': before, 'now': now, 'left': max(ordered - before, 0.0),
                                  'lines': lines, 'orders': orders})
        return found

    def _over_receipts_open(self):
        """Kelebihan yang belum diputuskan."""
        result = []
        for row in self._over_receipts():
            accepted = json.loads(row['picking'].over_receipt_accepted or '{}').get(str(row['product'].id), 0)
            if row['product'].uom_id.compare(row['now'], accepted) > 0:
                result.append(row)
        return result

    @api.model
    def _over_receipt_text(self, row, taken=None):
        digits = self.env['decimal.precision'].precision_get('Product Unit')

        def number(value):
            text = float_repr(value, digits)
            return text.rstrip('0').rstrip('.').replace('.', ',') if '.' in text else text
        text = self.env._('%(product)s: datang %(now)s %(uom)s, dipesan %(ordered)s', product=row['product'].display_name, now=number(row['now']),
                          uom=row['product'].uom_id.name, ordered=number(row['ordered']))
        if row['before'] > 0:
            text += self.env._(' dan %s sudah diterima sebelumnya', number(row['before']))
        return text if taken is None else text + self.env._(', diterima %s', number(taken))

    def _pre_action_done_hook(self):
        rows = self._over_receipts_open()
        if rows:
            return self.env['clickerp.over.receipt'].create({
                'picking_ids': [Command.set(self.ids)],
                'line_ids': [Command.create({'picking_id': row['picking'].id, 'product_id': row['product'].id, 'uom_id': row['product'].uom_id.id, 'ordered': row['ordered'],
                                             'before': row['before'], 'now': row['now'], 'excess': row['now'] - row['left']}) for row in rows]})._open()
        return super()._pre_action_done_hook()

    def _action_done(self):
        rows = self.filtered('over_receipt_accepted')._over_receipts()
        result = super()._action_done()
        for picking in self.filtered(lambda p: p.state == 'done'):
            mine = [row for row in rows if row['picking'] == picking]
            if mine:
                picking._over_receipt_tell(mine, self.env._('Diterima melebihi pesanan'), [self._over_receipt_text(row) for row in mine], picking.over_receipt_reason)
        return result

    def _over_receipt_tell(self, rows, title, texts, reason=None):
        """Catat di transfernya, dan beri tahu pembelinya: aktivitas bila barangnya terlanjur masuk, catatan bila kelebihannya ditolak."""
        self.ensure_one()
        body = Markup('<b>%s</b><ul>%s</ul>') % (title, Markup().join(Markup('<li>%s</li>') % text for text in texts))
        if reason:
            body += Markup('<div>%s %s</div>') % (self.env._('Alasan:'), reason)
        author = self.env.user.partner_id.id
        self.message_post(body=body, author_id=author)
        note = body + Markup('<div>%s %s</div>') % (self.env._('Penerimaan:'), self._get_html_link())
        for order in rows[0]['orders'].sudo():
            if reason and order.user_id.active:
                order.activity_schedule('mail.mail_activity_data_todo', user_id=order.user_id.id, summary=self.env._('Penerimaan melebihi pesanan'),
                                        note=note + Markup('<div>%s</div>') % self.env._('Sepakati dengan vendor: tambah jumlah order, atau retur kelebihannya.'))
            else:
                order.message_post(body=note, author_id=author)


class OverReceipt(models.TransientModel):
    _name = 'clickerp.over.receipt'
    _description = 'Jumlah Melebihi Pesanan'

    picking_ids = fields.Many2many('stock.picking', string='Penerimaan', readonly=True)
    line_ids = fields.One2many('clickerp.over.receipt.line', 'wizard_id', 'Barang', readonly=True)
    reason = fields.Text('Alasan')

    def _open(self):
        # Pilihan sebelumnya (mis. backorder) dibawa di konteks supaya tidak ditanyakan ulang sesudah jendela ini.
        context = {key: value for key, value in self.env.context.items() if not key.startswith('default_')}
        context['scan_message'] = self.env._('Jumlahnya melebihi pesanan: %s. Pilih “Terima Sesuai Pesanan” atau “Terima Semuanya”.',
                                             ', '.join(self.line_ids.product_id.mapped('display_name')))
        return {'type': 'ir.actions.act_window', 'name': self.env._('Jumlah Melebihi Pesanan'), 'res_model': self._name, 'res_id': self.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new', 'context': context}

    def _resume(self):
        pickings = self.env['stock.picking'].browse(self.env.context.get('button_validate_picking_ids')) or self.picking_ids
        return pickings.button_validate()

    def action_take_ordered(self):
        """Jumlahnya diturunkan ke yang dipesan. Kelebihannya tidak masuk stok dan tidak ditagihkan."""
        self.ensure_one()
        self.picking_ids.check_access('write')
        rows = self.picking_ids._over_receipts_open()
        for row in rows:
            product, left = row['product'], row['left']
            lines = row['lines'].with_env(self.env).sorted(lambda l: (not l.move_id.purchase_line_id, l.id))     # tambahan di luar order dikurangi lebih dulu
            if product.tracking in ('lot', 'serial') and len(lines) > 1 and product.uom_id.compare(left, 0) > 0:
                raise UserError(self.env._(
                    '%(product)s memakai nomor lot atau seri, jadi pilih sendiri yang ditolak. Hapus nomor yang tidak diterima di %(picking)s sampai sisanya %(left)g %(uom)s, lalu klik Validasi lagi.',
                    product=product.display_name, picking=row['picking'].name, left=left, uom=product.uom_id.name))
            for line in lines:
                keep = min(left, line.quantity_product_uom)
                left -= keep
                move = line.move_id
                if product.uom_id.compare(keep, 0) <= 0:
                    line.unlink()
                    if not move.move_line_ids:
                        move.picked = False
                elif product.uom_id.compare(keep, line.quantity_product_uom) < 0:
                    line.quantity = product.uom_id._compute_quantity(keep, line.uom_id)
        for picking in self.picking_ids:
            mine = [row for row in rows if row['picking'] == picking]
            if mine:
                picking._over_receipt_tell(mine, self.env._('Vendor mengirim lebih dari pesanan; kelebihannya tidak diterima'),
                                           [self.env['stock.picking']._over_receipt_text(row, row['left']) for row in mine])
        return self._resume()

    def action_take_all(self):
        self.ensure_one()
        reason = (self.reason or '').strip()
        if not reason:
            raise UserError(self.env._('Tulis alasannya dulu, mis. “bonus dari vendor”. Alasannya dibaca bagian Pembelian.'))
        self.picking_ids.check_access('write')
        for picking in self.picking_ids:
            mine = [row for row in picking.browse(self.picking_ids.ids)._over_receipts_open() if row['picking'] == picking]
            if mine:
                accepted = {**json.loads(picking.over_receipt_accepted or '{}'), **{str(row['product'].id): row['now'] for row in mine}}
                picking.write({'over_receipt_reason': reason, 'over_receipt_accepted': json.dumps(accepted)})
        return self._resume()


class OverReceiptLine(models.TransientModel):
    _name = 'clickerp.over.receipt.line'
    _description = 'Barang yang Melebihi Pesanan'

    wizard_id = fields.Many2one('clickerp.over.receipt', required=True, ondelete='cascade')
    picking_id = fields.Many2one('stock.picking', 'Penerimaan', readonly=True)
    product_id = fields.Many2one('product.product', 'Barang', readonly=True)
    uom_id = fields.Many2one('uom.uom', 'Satuan', readonly=True)
    ordered = fields.Float('Dipesan', digits='Product Unit', readonly=True)
    before = fields.Float('Sudah Diterima', digits='Product Unit', readonly=True)
    now = fields.Float('Datang Sekarang', digits='Product Unit', readonly=True)
    excess = fields.Float('Kelebihan', digits='Product Unit', readonly=True)
