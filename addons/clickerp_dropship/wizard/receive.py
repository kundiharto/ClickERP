import re

from odoo import Command, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.purchase import BUYER


class DropshipReceive(models.TransientModel):
    _name = 'clickerp.dropship.receive'
    _description = 'Kiriman Langsung ke Pelanggan'

    purchase_id = fields.Many2one('purchase.order', 'PO', required=True, readonly=True)
    picking_number = fields.Integer(required=True, readonly=True)
    waybill = fields.Char('Nomor Resi')
    arrived_on = fields.Date('Diterima Pelanggan', default=lambda s: s.env.company._clickerp_local_day(), help='Garansinya dihitung dari tanggal ini.')
    receiver = fields.Char('Nama Penerima')
    proof_ids = fields.Many2many('ir.attachment', string='Bukti Terima')
    proof_shared = fields.Boolean('Bukti Boleh Dilihat Sales', help='Surat jalan pemasok biasanya memuat nama pemasoknya. Centang hanya bila sudah aman.')
    pay_note = fields.Char(readonly=True)
    pay_reason = fields.Char('Alasan Dikirim Sebelum Dibayar')
    line_ids = fields.One2many('clickerp.dropship.receive.line', 'receive_id', 'Barang')

    def _picking(self):
        self.ensure_one()
        if not self.env.user.has_group(BUYER):
            raise AccessError(self.env._('Bukti terimanya dicatat oleh Pembelian.'))
        self.purchase_id.check_access('write')
        picking = self.purchase_id.sudo()._direct_pickings().filtered(lambda p: p.id == self.picking_number)
        if not picking:
            raise UserError(self.env._('Kiriman ini sudah dicatat. Muat ulang halamannya.'))
        if picking.dp_held or picking.stage_held:
            if not (self.pay_reason or '').strip():
                raise UserError(self.env._('Pembayaran pelanggan belum diterima: %s. Bila barangnya memang sudah berangkat, tulis alasannya di “Alasan Dikirim Sebelum Dibayar”.', self.pay_note or picking.sale_id.name))
            picking.write({'dp_override_reason': self.pay_reason.strip(), 'dp_override_uid': self.env.uid, 'dp_override_date': fields.Datetime.now()})
            for order in picking.move_ids.sale_line_id.order_id:
                order.message_post(body=self.env._('Dikirim pemasok sebelum pembayarannya diterima. Alasan dari %(u)s: %(r)s', u=self.env.user.name, r=self.pay_reason.strip()), partner_ids=order.user_id.partner_id.ids)
        return picking

    def action_shipped(self):
        """Baru berangkat: resinya saja."""
        picking = self._picking()
        if not (self.waybill or '').strip():
            raise UserError(self.env._('Isi nomor resinya.'))
        picking.expedition_ref = self.waybill.strip()
        self._tell(picking, self.env._('Barang dikirim pemasok langsung ke pelanggan. Resi: %s', picking.expedition_ref))
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}

    def action_received(self):
        picking = self._picking()
        if not self.arrived_on or self.arrived_on > self.env.company._clickerp_local_day():
            raise UserError(self.env._('Isi tanggal diterimanya, paling lambat hari ini.'))
        for row in self.line_ids:
            move = picking.move_ids.filtered(lambda m, n=row.move_number: m.id == n)
            serials = [part.strip() for part in re.split(r'[,;\n]+', row.serials or '') if part.strip()]
            if move.uom_id.compare(row.qty, move.product_uom_qty) > 0 or row.qty < 0:
                raise UserError(self.env._('%(p)s dipesan %(q)g, jadi yang diterima tidak bisa lebih.', p=row.product_id.display_name, q=move.product_uom_qty))
            tracked = move.product_id.tracking
            free = move.product_id._serial_free(picking.picking_type_id)      # perusahaan memilih tidak meminta nomornya di sini
            if free and not serials:
                tracked = 'none'
            if tracked == 'serial' and row.qty and len(serials) != int(row.qty):
                raise UserError(self.env._('%(p)s butuh %(q)g nomor seri, baru terisi %(n)s.', p=row.product_id.display_name, q=row.qty, n=len(serials)))
            if tracked == 'lot' and row.qty and len(serials) != 1:
                raise UserError(self.env._('Isi satu nomor lot untuk %s.', row.product_id.display_name))
            move.move_line_ids.unlink()
            place = {'picking_id': picking.id, 'product_id': move.product_id.id, 'location_id': move.location_id.id, 'location_dest_id': move.location_dest_id.id, 'uom_id': move.uom_id.id}
            names = serials if tracked == 'serial' else [serials[0] if serials else False]
            if row.qty:
                move.move_line_ids = [Command.create({**place, 'quantity': row.qty / len(names), **({'lot_name': name, 'serial_checked': True} if tracked != 'none' else {})}) for name in names]
            move.picked = bool(row.qty)
        if not any(self.line_ids.mapped('qty')):
            raise UserError(self.env._('Belum ada barang yang diterima.'))
        if self.waybill:
            picking.expedition_ref = self.waybill.strip()
        done = picking.with_context(skip_backorder=True).button_validate()
        if picking.state != 'done':
            raise UserError(self.env._('Kirimannya belum bisa diselesaikan: %s', done if isinstance(done, str) else self.env._('periksa jumlah dan nomor serinya.')))
        moment = self.env.company._clickerp_local_day()
        if self.arrived_on != moment:
            when = fields.Datetime.now().replace(year=self.arrived_on.year, month=self.arrived_on.month, day=self.arrived_on.day)
            picking.date_done = when
            picking.move_ids.move_line_ids.date = when
        for proof in self.proof_ids.sudo():
            proof.write({'res_model': 'stock.picking', 'res_id': picking.id})
        self._tell(picking, self.env._('Barang kiriman pemasok sudah diterima pelanggan pada %(day)s%(who)s.', day=fields.Date.to_string(self.arrived_on), who=self.env._(' oleh %s', self.receiver) if self.receiver else ''), self.proof_ids)
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}

    def _tell(self, picking, text, proofs=None):
        """Sales diberi kabar di pesanannya, tanpa nama pemasok dan harga beli."""
        picking.message_post(body=text, attachment_ids=proofs.ids if proofs else [])
        for order in picking.move_ids.sale_line_id.order_id:
            copies = [proof.copy({'res_model': 'sale.order', 'res_id': order.id}).id for proof in proofs.sudo()] if proofs and self.proof_shared else []
            told = text if copies or not proofs else f'{text} {self.env._("Bukti terimanya disimpan Pembelian.")}'
            order.message_post(body=told, attachment_ids=copies, partner_ids=order.user_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')


class DropshipReceiveLine(models.TransientModel):
    _name = 'clickerp.dropship.receive.line'
    _description = 'Barang Kiriman Langsung'

    receive_id = fields.Many2one('clickerp.dropship.receive', required=True, ondelete='cascade')
    move_number = fields.Integer(readonly=True)
    product_id = fields.Many2one('product.product', 'Barang', readonly=True)
    tracking = fields.Selection(related='product_id.tracking')
    ordered = fields.Float('Dipesan', readonly=True, digits='Product Unit')
    qty = fields.Float('Diterima', digits='Product Unit')
    serials = fields.Char('Nomor Seri')
