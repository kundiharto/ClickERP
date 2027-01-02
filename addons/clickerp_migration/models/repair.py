"""Perbaikan alat pelanggan. Yang sudah selesai menjadi riwayat alatnya; yang masih dikerjakan dilanjutkan di sini."""
from odoo import models
from odoo.tools import format_amount

from markupsafe import Markup

from ..lib import rules
from .partner import ref

STATES = {'draft': 'draft', 'confirmed': 'confirmed', 'ready': 'confirmed', 'under_repair': 'confirmed', '2binvoiced': 'done', 'invoice_except': 'done', 'done': 'done', 'cancel': 'cancel'}


class RepairWorker(models.AbstractModel):
    _name = 'clickerp.migration.repair'
    _inherit = 'clickerp.migration.trade'
    _description = 'Migrasi Perbaikan'
    _title, _model, _waits = 'Perbaikan', 'repair.order', True
    _heads = ('name', 'state', 'description', 'internal_notes', 'quotation_notes', 'product_id', 'product_qty', 'product_uom', 'lot_id', 'partner_id', 'user_id', 'schedule_date', 'priority', 'amount_total', 'create_date')
    _parts = ('name', 'product_id', 'product_uom_qty', 'price_subtotal')

    def _reasons(self):
        return {'nothing': self.env._('Produknya tidak ada')}

    def _pull(self, part, source):
        rows = source.rows(self._model, self._domain(part, source), ['write_date', *self._heads], limit=300, order='id')
        self._with_lines(source, rows, 'repair.line', 'repair_id', self._parts)
        parts = {row['id']: row['lines'] for row in rows}
        self._with_lines(source, rows, 'repair.fee', 'repair_id', self._parts)
        for row in rows:
            row['items'] = [*parts[row['id']], *row.pop('lines')]
        return rows

    def _shape(self, part, rows):
        return [(number, payload, {'keys': self._keys({**payload, 'lines': [{'product_id': payload.get('product_id')}]})}) for number, payload, _extra in super()._shape(part, rows)]

    def _note(self, part, old):
        """Suku cadang dan jasanya ditulis sebagai catatan: biayanya sudah ada di faktur lamanya."""
        currency, pieces = part.migration_id.company_id.currency_id, [Markup('<p>%s</p>') % old['description'] if old.get('description') else '', *(rules.html_or_empty(old.get(name)) for name in ('internal_notes', 'quotation_notes'))]
        rows = [Markup('<li>%s: %s, %s</li>') % (line.get('name') or '-', f"{line.get('product_uom_qty') or 0:g}", format_amount(self.env, line.get('price_subtotal') or 0, currency)) for line in old['items']]
        if rows:
            pieces.append(Markup('<p>%s</p><ul>%s</ul>') % (self.env._('Pekerjaan dan suku cadang di sistem lama:'), Markup('').join(rows)))
        if old['state'] == 'under_repair':
            pieces.append(Markup('<p>%s</p>') % self.env._('Sedang dikerjakan saat pindah dari sistem lama.'))
        return Markup('').join(Markup(piece) for piece in pieces if piece) or False

    def _load(self, part, items):
        migration, company = part.migration_id, part.migration_id.company_id
        Repair, maps = self.env['repair.order'].with_company(company), self._maps(migration, items, partner=(('partner_id',), ()), product=(('product_id',), ()), lot=(('lot_id',), ()), user=(('user_id',), ()))
        kind = self.env['stock.picking.type'].search([('code', '=', 'repair_operation'), ('company_id', '=', company.id)], limit=1)
        for item in items:
            old, product = item.payload, self.env['product.product'].browse(maps['product'].get(ref(item.payload.get('product_id')), 0))
            if not product:
                item.write({'status': 'skipped', 'reason': 'nothing'})
                continue
            values = {'partner_id': maps['partner'].get(ref(old.get('partner_id'))) or False, 'user_id': maps['user'].get(ref(old.get('user_id'))) or False, 'internal_notes': self._note(part, old), 'state': STATES.get(old['state'], 'draft'),
                      'lot_id': maps['lot'].get(ref(old.get('lot_id'))) or False, 'priority': old.get('priority') if old.get('priority') in ('0', '1') else '0'}
            if repair := Repair.browse(item.res_id).exists():
                item._settle(repair, values)
                continue
            repair = Repair.create({**values, 'name': old['name'], 'product_id': product.id, 'product_qty': old.get('product_qty') or 1, 'uom_id': product.uom_id.id, 'picking_type_id': kind.id, 'company_id': company.id, 'schedule_date': old.get('schedule_date') or old['create_date']})
            item._remember(repair, list(values))
            self._dated('repair_order', [(old.get('create_date'), repair.id)])
            repair.invalidate_recordset(['create_date'])

    def _extra(self, part, source):
        names = [item.payload['name'] for item in self.env['clickerp.migration.item']._find(part.migration_id, 'repair')]
        for kind in self.env['stock.picking.type'].search([('code', '=', 'repair_operation'), ('company_id', '=', part.migration_id.company_id.id)]):
            self._bump(kind.sequence_id, names)
        return 0
