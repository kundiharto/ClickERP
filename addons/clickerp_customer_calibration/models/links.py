"""Jalan ke Alat Pelanggan dari dokumen yang sudah biasa dibuka orang."""
from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import UserError


class ResPartner(models.Model):
    _inherit = 'res.partner'

    recal_unit_count = fields.Integer('Alat Pelanggan', compute='_compute_recal_unit_count')

    @api.depends_context('uid')
    def _compute_recal_unit_count(self):
        Unit = self.env['clickerp.customer.unit']
        counts = dict(Unit._read_group([('partner_id', 'in', self.commercial_partner_id.ids)], ['partner_id'], ['__count'])) if Unit.has_access('read') else {}
        for rec in self:
            rec.recal_unit_count = counts.get(rec.commercial_partner_id, 0)

    def action_recal_units(self):
        self.ensure_one()
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_customer_calibration.action_unit'), 'domain': [('partner_id', '=', self.commercial_partner_id.id)], 'context': {'default_partner_id': self.commercial_partner_id.id}}


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    recal_unit_count = fields.Integer('Alat yang Dikalibrasi', compute='_compute_recal_unit_count')

    def _compute_recal_unit_count(self):
        for rec in self:
            rec.recal_unit_count = self.env['clickerp.customer.unit'].sudo().search_count([('service_line_id', 'in', rec.order_line.ids)]) if rec.order_line.ids else 0

    def action_recal_units(self):
        self.ensure_one()
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_customer_calibration.action_unit'), 'domain': [('service_line_id', 'in', self.order_line.ids)], 'context': {}}


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    recal_possible = fields.Boolean(compute='_compute_recal_possible', compute_sudo=True)

    def _compute_recal_possible(self):
        for rec in self:
            rec.recal_possible = rec.picking_type_code == 'outgoing' and rec.state in ('assigned', 'done') and any(rec.move_ids.product_id.product_tmpl_id.mapped('recal_effective'))

    def action_calibration_results(self):
        """Lembar hasil dari surat jalan: satu untuk setiap alat, dengan nomor seri yang sudah terisi."""
        self.ensure_one()
        Result, Unit = self.env['clickerp.calibration.result'], self.env['clickerp.customer.unit']
        Result.check_access('create')
        partner = self.sudo().sale_id.partner_id.commercial_partner_id or self.partner_id.commercial_partner_id
        found, vals_list = Result.sudo().search([('picking_id', '=', self.id), ('state', '!=', 'replaced')]), []
        wanted = defaultdict(int)
        for line in self.move_line_ids.filtered(lambda l: l.product_id.product_tmpl_id.recal_effective):
            wanted[line.product_id, line.lot_id.name if line.product_id.tracking == 'serial' else False] += int(line.quantity_product_uom)
        for (product, serial), count in wanted.items():
            made = found.filtered(lambda r: r.product_id == product and (not serial or r.serial == serial))
            units = Unit.sudo().search([('picking_id', '=', self.id), ('product_id', '=', product.id), ('result_ids', '=', False), *([('serial', '=', serial)] if serial else [])])
            singles = [one for unit in units for one in unit._singles()]
            for index in range(max(count - len(made), 0)):
                vals_list.append(Result._vals_for(product=product, partner=partner, company=self.company_id, unit=singles[index] if index < len(singles) else None, serial=serial, picking=self))
        results = found | Result.sudo().create(vals_list)
        if not results:
            raise UserError(self.env._('Tidak ada barang yang dikalibrasi berkala di surat jalan ini.'))
        return Unit._open_records(results.with_env(self.env), self.env._('Hasil Kalibrasi'))
