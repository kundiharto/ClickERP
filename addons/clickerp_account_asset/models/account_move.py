from odoo import fields, models
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'

    asset_id = fields.Many2one('account.asset', 'Aset', index='btree_not_null', copy=False, readonly=True)
    asset_move_type = fields.Selection([('depreciation', 'Penyusutan'), ('disposal', 'Pelepasan')], 'Jenis Entri Aset', copy=False, readonly=True)

    def _post(self, soft=True):
        posted = super()._post(soft)
        for move in posted.filtered(lambda m: m.move_type == 'in_invoice'):
            for line in move.line_ids.filtered(lambda l: l.account_id.create_asset != 'no' and l.debit > 0 and not l.asset_ids):
                self._clickerp_create_assets(line)
        return posted

    def _clickerp_create_assets(self, line):
        acc = line.account_id
        qty = int(line.quantity) if acc.multiple_assets_per_line and line.quantity and line.quantity > 1 else 1
        Asset = self.env['account.asset']
        for _i in range(qty):
            vals = {'name': line.name or line.move_id.name, 'original_value': line.balance / qty, 'acquisition_date': line.move_id.invoice_date or line.move_id.date,
                    'account_asset_id': acc.id, 'company_id': line.company_id.id, 'original_move_line_ids': [(4, line.id)],
                    'analytic_distribution': line.analytic_distribution or False}
            if acc.asset_model_id:
                vals.update(Asset._model_vals(acc.asset_model_id), model_id=acc.asset_model_id.id)
            asset = Asset.create(vals)
            if acc.create_asset == 'validate':
                asset.validate()

    def button_draft(self):
        for move in self:
            running = move.line_ids.asset_ids.filtered(lambda a: a.state not in ('draft', 'cancelled', 'model'))
            if running:
                raise UserError('Tagihan ini sudah membentuk aset yang berjalan. Atur aset ke draf atau batalkan dulu: ' + ', '.join(running.mapped('name')))
            move.line_ids.asset_ids.filtered(lambda a: a.state == 'draft').unlink()
        return super().button_draft()


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    asset_ids = fields.Many2many('account.asset', 'account_asset_move_line_rel', 'line_id', 'asset_id', 'Aset', copy=False)

    def action_clickerp_create_asset(self):
        lines = self.filtered(lambda l: l.debit > 0)
        if not lines:
            raise UserError('Pilih item jurnal debit untuk dijadikan aset.')
        assets = self.env['account.asset'].clickerp_create_from_lines(lines)
        return {'type': 'ir.actions.act_window', 'name': 'Aset', 'res_model': 'account.asset', 'view_mode': 'list,form', 'domain': [('id', 'in', assets.ids)]}
