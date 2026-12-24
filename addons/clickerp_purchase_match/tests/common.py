from odoo import fields
from odoo.addons.account.tests.common import AccountTestInvoicingCommon


class MatchCommon(AccountTestInvoicingCommon):

    @classmethod
    def get_default_groups(cls):
        # Bila Product Intelligence terpasang, membuat produk dan kategorinya butuh izin Admin Produk.
        groups = super().get_default_groups()
        product_admin = cls.env.ref('clickerp_pi_core.group_pi_product_admin', raise_if_not_found=False)
        return groups | product_admin if product_admin else groups

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.unit = cls.env.ref('uom.product_uom_unit')
        cls.dozen = cls.env.ref('uom.product_uom_dozen')
        cls.vendor = cls.env['res.partner'].create({'name': 'Vendor Cocok'})
        cls.goods = cls._product('Kertas A4')
        cls.service = cls._product('Jasa Servis', type='service')
        cls.prepaid = cls._product('Mesin Impor', purchase_method='purchase')

    @classmethod
    def _product(cls, name, **vals):
        return cls.env['product.product'].create({'name': name, 'type': 'consu', 'purchase_method': 'receive', 'supplier_taxes_id': False, **vals})

    def _po(self, *lines, currency=None, confirm=True):
        """Tiap baris: (produk, jumlah, harga[, satuan[, diskon]])."""
        po = self.env['purchase.order'].create({
            'partner_id': self.vendor.id, 'currency_id': (currency or self.company.currency_id).id,
            'order_line': [(0, 0, {'product_id': p.id, 'name': p.name, 'product_qty': q, 'price_unit': price, 'tax_ids': False,
                                   'uom_id': (rest[0] if rest else p.uom_id).id, 'discount': rest[1] if len(rest) > 1 else 0})
                           for p, q, price, *rest in lines]})
        if confirm:
            po.button_confirm()
        return po

    def _receive(self, po, qty=None):
        picking = po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty if qty is None else qty
            move.picked = True
        res = picking.button_validate()
        if isinstance(res, dict):
            wizard = self.env[res['res_model']].with_context(**res['context']).create({})
            wizard.process()
        self.assertEqual(picking.state, 'done')
        return picking

    def _return(self, picking, qty):
        back = picking._create_return()
        back.move_ids.write({'product_uom_qty': qty, 'to_refund': True})
        back.action_assign()
        back.move_ids.write({'quantity': qty, 'picked': True})
        back.button_validate()
        self.assertEqual(back.state, 'done')
        return back

    def _bill(self, *lines, move_type='in_invoice', post=True, currency=None, **vals):
        """Tiap baris: (baris order atau None, jumlah, harga[, nilai tambahan])."""
        move = self.env['account.move'].create({
            'move_type': move_type, 'partner_id': self.vendor.id, 'invoice_date': fields.Date.today(),
            'currency_id': (currency or self.company.currency_id).id, **vals,
            'invoice_line_ids': [(0, 0, {
                'product_id': pol.product_id.id if pol else False, 'name': pol.name if pol else 'Ongkir', 'quantity': qty, 'price_unit': price,
                'purchase_line_id': pol.id if pol else False, 'tax_ids': False, **({'product_uom_id': pol.uom_id.id} if pol else {}),
                **(extra[0] if extra else {})}) for pol, qty, price, *extra in lines]})
        if post:
            move.action_post()
        return move

    def _pay(self, moves, **vals):
        wizard = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=moves.ids).create(vals)
        return wizard._create_payments()
