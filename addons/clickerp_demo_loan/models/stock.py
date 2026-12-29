from odoo import fields, models


class StockMove(models.Model):
    _inherit = 'stock.move'

    demo_line_id = fields.Many2one('clickerp.demo.loan.line', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    def _prepare_merge_moves_distinct_fields(self):
        return [*super()._prepare_merge_moves_distinct_fields(), 'demo_line_id']      # tiap unit punya nomor dan pinjamannya sendiri

    def _prepare_move_split_vals(self, qty):
        return {**super()._prepare_move_split_vals(qty), 'demo_line_id': self.demo_line_id.id}

    def _action_done(self, cancel_backorder=False):
        moves = super()._action_done(cancel_backorder=cancel_backorder)
        moves.sudo().demo_line_id.loan_id._settle()
        return moves


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    demo_loan_id = fields.Many2one('clickerp.demo.loan', 'Pinjaman Demo', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    def _create_backorder_picking(self):
        rest = super()._create_backorder_picking()
        rest.demo_loan_id = self.demo_loan_id       # sisanya tetap milik pinjaman yang sama
        return rest

    def action_cancel(self):
        """Transfer yang dibatalkan Gudang membuka lagi pinjamannya, supaya tidak menunggu selamanya."""
        res = super().action_cancel()
        for loan in self.sudo().demo_loan_id.filtered(lambda l: l.state == 'ready' and not self.env.context.get('demo_cancel') and not l.picking_ids.filtered(lambda p: p.state != 'cancel')):
            loan.state = 'draft'
            loan.message_post(body=self.env._('Transfernya dibatalkan Gudang, jadi pinjamannya kembali ke draf.'), partner_ids=loan.user_id.partner_id.ids)
        return res
