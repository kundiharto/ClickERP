"""Packing list di layar Barcode: dicari dan dipindai dengan nomor packing list atau nomor resinya."""
from odoo import api, models
from odoo.fields import Domain


class ClickerpBarcodeService(models.AbstractModel):
    _inherit = 'clickerp.barcode.service'

    @api.model
    def _resolve(self, barcode, context=None):
        found = super()._resolve(barcode, context)
        code = (barcode or '').strip()
        if found['type'] != 'unknown' or not code:
            return found
        exact = code.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        packing = self.env['stock.picking.batch'].search([('packing_list', '=', True), ('state', '=', 'in_progress'), '|', ('list_ref', '=ilike', exact), ('waybill_ref', '=ilike', exact)], limit=2)
        if len(packing) != 1:
            return found
        return {'type': 'document', 'barcode': code, 'model': packing._name, 'id': packing.id, 'name': packing.display_name}

    @api.model
    def list_documents(self, kind, type_id=False, search='', limit=60):
        if kind != 'batch':
            return super().list_documents(kind, type_id=type_id, search=search, limit=limit)
        self._check_access()
        domain = Domain('state', 'in', ('draft', 'in_progress'))
        if search:
            domain &= Domain.OR([[(name, 'ilike', search)] for name in ('name', 'list_ref', 'waybill_ref', 'list_picking_ids.partner_id.name')])
        batches = self.env['stock.picking.batch'].search(domain, order='packing_list desc, eta, id desc', limit=min(int(limit or 60), 200))
        return [{'model': batch._name, 'id': batch.id, 'name': batch.display_name, 'state': batch.state, 'partner': ', '.join(batch.list_vendor_ids.mapped('display_name')),
                 'origin': self.env._('%s penerimaan', len(batch.picking_ids)) if batch.packing_list else self.env._('%s operasi', len(batch.picking_ids)),
                 'date': f'{batch.eta} 05:00:00' if batch.eta else ''} for batch in batches]
