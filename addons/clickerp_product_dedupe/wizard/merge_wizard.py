from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.pair import MANAGER

COST = 'clickerp_pi_core.group_pi_cost'
COMPARE = {
    'product': ['name', 'default_code', 'barcode', 'pi_part_number', 'pi_brand', 'pi_model', 'categ_id', 'uom_id', 'list_price'],
    'category': ['complete_name', 'property_cost_method', 'property_valuation'],
}


class MergeWizard(models.TransientModel):
    _name = 'clickerp.merge.wizard'
    _description = 'Bandingkan & Gabung'

    kind = fields.Selection([('product', 'Produk'), ('category', 'Kategori')], required=True, readonly=True)
    product_a_id = fields.Many2one('product.template', readonly=True, ondelete='cascade')
    product_b_id = fields.Many2one('product.template', readonly=True, ondelete='cascade')
    category_a_id = fields.Many2one('product.category', readonly=True, ondelete='cascade')
    category_b_id = fields.Many2one('product.category', readonly=True, ondelete='cascade')
    keep = fields.Selection([('a', 'A'), ('b', 'B')], 'Yang Dipertahankan', required=True, default='a')
    preview = fields.Html(compute='_compute_preview', sanitize=False)
    blocker = fields.Text(compute='_compute_preview')
    effects = fields.Text('Yang Ikut Berubah', compute='_compute_preview')

    def _sides(self):
        self.ensure_one()
        return self[f'{self.kind}_a_id'], self[f'{self.kind}_b_id']

    def _winner_loser(self):
        a, b = self._sides()
        return (a, b) if self.keep == 'a' else (b, a)

    @api.depends('keep', 'kind', 'product_a_id', 'product_b_id', 'category_a_id', 'category_b_id')
    def _compute_preview(self):
        for wizard in self:
            winner, loser = (r.sudo() for r in wizard._winner_loser())
            wizard.blocker = '\n'.join(self.env[f'clickerp.{wizard.kind}.merge'].sudo()._blockers(winner, loser)) or False
            wizard.preview = wizard._render()
            wizard.effects = '\n'.join(self.env[f'clickerp.{wizard.kind}.merge'].sudo()._effects(winner, loser)) if winner and loser else False

    def _render(self):
        a, b = (r.sudo() for r in self._sides())
        rows = []
        for fname in COMPARE[self.kind]:
            field = a._fields.get(fname)
            if field:
                rows.append((field._description_string(self.env), self._show(a, field), self._show(b, field)))
        rows += self._usage_rows(a, b)
        head = Markup('<tr><th></th>%s%s</tr>') % tuple(
            Markup('<th>%s %s</th>') % (side.upper(), Markup('<span class="badge text-bg-success">%s</span>') % self.env._('dipertahankan')
                                        if self.keep == side else Markup('<span class="badge text-bg-secondary">%s</span>') % self.env._('diarsipkan'))
            for side in ('a', 'b'))
        body = Markup('').join(
            Markup('<tr class="%s"><td class="text-muted">%s</td><td>%s</td><td>%s</td></tr>') % ('' if left == right else 'fw-bold', label, left or '–', right or '–')
            for label, left, right in rows if left or right)
        return Markup('<table class="table table-sm mb-0"><thead>%s</thead><tbody>%s</tbody></table>') % (head, body)

    def _show(self, record, field):
        value = record[field.name]
        if field.type == 'many2one':
            return value.display_name or ''
        if field.type == 'selection':
            return dict(field._description_selection(self.env)).get(value, '')
        if field.name == 'list_price':
            return record.currency_id.format(value)
        return str(value or '')

    def _usage_rows(self, a, b):
        env = self.env
        service = env[f'clickerp.{self.kind}.merge'].sudo()
        if self.kind == 'category':
            return [(env._('Jumlah produk'), str(service._product_count(a)), str(service._product_count(b)))]
        rows = []
        left, right = service._variant(a), service._variant(b)
        if 'stock.quant' in env:
            rows.append((env._('Stok'), f'{left.qty_available:g} {left.uom_id.name}', f'{right.qty_available:g} {right.uom_id.name}'))
            if env.user.has_group(COST):
                money = env.company.currency_id.format
                rows.append((env._('Harga pokok'), money(left.standard_price), money(right.standard_price)))
        count_a, count_b = service._history(a), service._history(b)
        labels = {'sale.order.line': env._('Baris penjualan'), 'purchase.order.line': env._('Baris pembelian'),
                  'account.move.line': env._('Baris faktur dan jurnal'), 'stock.move': env._('Pergerakan stok')}
        return rows + [(label, str(count_a[m]), str(count_b[m])) for m, label in labels.items() if count_a.get(m) or count_b.get(m)]

    def action_merge(self):
        self.ensure_one()
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Manajer Duplikat Produk yang boleh menggabungkan data.'))
        winner, loser = self._winner_loser()
        if not winner or not loser:
            raise UserError(self.env._('Pilih dua data yang berbeda.'))
        self.env[f'clickerp.{self.kind}.merge']._run(winner, loser)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'title': self.env._('Sudah digabung'), 'message': self.env._('"%(a)s" diarsipkan, isinya pindah ke "%(b)s".', a=loser.name, b=winner.name),
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}
