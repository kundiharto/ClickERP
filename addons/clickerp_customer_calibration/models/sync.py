"""Isi daftar Alat Pelanggan dari pengiriman. Aman dijalankan berulang: yang sudah tercatat tidak dibuat dua kali, dan yang diretur dikeluarkan."""
from collections import defaultdict

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class CustomerUnit(models.Model):
    _inherit = 'clickerp.customer.unit'

    @api.model
    def _cron_sync(self):
        for company in self.env['res.company'].sudo().search([]):
            self._sync_deliveries(company)

    @api.model
    def _sync_deliveries(self, company):
        self = self.sudo().with_company(company).with_context(tracking_disable=True, mail_create_nolog=True, active_test=False)
        Line = self.env['stock.move.line']
        products = self.env['product.product'].search([('product_tmpl_id.recal_effective', '>', 0)])
        since = fields.Datetime.now() - relativedelta(months=self.env['clickerp.recal.policy']._for(company).history_months)
        fresh = Line.search([*Line._delivered_domain(company), ('product_id', 'in', products.ids), ('date', '>=', since)])
        known = self.search([('company_id', '=', company.id), ('move_line_id', '!=', False)]).grouped('move_line_id')
        lines = (fresh | Line.browse([line.id for line in known])).sorted(lambda l: (l.date, l.id))
        kept, vals_list = self._still_there(lines), []
        loose = {(u.product_id.id, u.serial.lower()): u for u in self.search([('company_id', '=', company.id), ('move_line_id', '=', False), ('active', '=', True), ('serial', '!=', False)])}
        for line in lines:
            if line in known:
                known[line]._follow_returns(kept[line])
                continue
            customer = line._delivery_customer()
            if kept[line] <= 0 or not customer or customer == company.partner_id:
                continue
            serial = line.lot_id.name if line.product_id.tracking == 'serial' else False
            vals = self._vals_from_delivery(line, customer, serial, kept[line])
            typed = loose.get((line.product_id.id, (serial or '').lower()))
            if typed:       # sudah didaftarkan dengan tangan: dilengkapi, bukan digandakan
                typed.write(vals)
                continue
            vals_list.append(vals)
        units = self.create(vals_list)
        units._adopt_results()
        return len(units)

    def _still_there(self, lines):
        """{baris pengiriman: jumlah yang masih di pelanggan}. Nomor seri yang kembali atau dikirim lagi kemudian tidak lagi dihitung di kiriman lamanya."""
        Line, last = self.env['stock.move.line'], {}
        serials = lines.filtered(lambda l: l.lot_id and l.product_id.tracking == 'serial')
        for moved in Line.search([('lot_id', 'in', serials.lot_id.ids), ('state', '=', 'done'), '|', ('location_id.usage', '=', 'customer'), ('location_dest_id.usage', '=', 'customer')]):
            last[moved.lot_id] = max(last.get(moved.lot_id, (moved.date, 0)), (moved.date, moved.id))
        back = defaultdict(float)
        for move, qty in Line._read_group([('move_id.origin_returned_move_id', 'in', (lines - serials).move_id.ids), ('state', '=', 'done')], ['move_id'], ['quantity_product_uom:sum']):
            back[move.origin_returned_move_id] += qty
        kept = {}
        for line in lines:
            if line in serials:
                kept[line] = line.quantity_product_uom if last.get(line.lot_id) == (line.date, line.id) else 0
                continue
            gone = min(back[line.move_id], line.quantity_product_uom)
            back[line.move_id] -= gone
            kept[line] = line.quantity_product_uom - gone
        return kept

    def _vals_from_delivery(self, line, customer, serial, qty):
        order, before = line.move_id.sale_line_id.order_id, self.browse()
        if serial:      # pernah di pelanggan yang sama, mis. kembali setelah diservis: riwayat kalibrasinya dibawa
            before = self.search([('lot_id', '=', line.lot_id.id), ('partner_id', '=', customer.id), ('last_calibrated', '!=', False)], order='last_calibrated desc', limit=1)
        return {'company_id': line.company_id.id, 'partner_id': customer.id, 'contact_id': (order.partner_id or line.picking_id.partner_id).id, 'product_id': line.product_id.id,
                'serial': serial, 'lot_id': line.lot_id.id, 'qty': qty, 'delivered_on': line._delivery_date(), 'order_id': order.id, 'order_name': order.name,
                'picking_id': line.picking_id.id, 'picking_name': line.picking_id.name, 'move_line_id': line.id, **({'last_calibrated': before.last_calibrated} if before else {})}

    def _follow_returns(self, kept):
        """Retur mengurangi baris tanpa nomor seri lebih dulu. Bila semuanya bernomor, orang yang memilih mana yang kembali."""
        active = self.filtered('active')
        over = sum(active.mapped('qty')) - kept
        if over > 0:
            blank = active.filtered(lambda u: not u.serial) if kept else active
            for unit in blank:
                gone = min(over, unit.qty)
                over -= gone
                unit._store({'active': False, 'hold_reason': self.env._('Diretur')} if gone == unit.qty else {'qty': unit.qty - gone})
                if over <= 0:
                    break
        check = over > 0
        wrong = active.filtered(lambda u: u.active and u.return_check != check)
        if wrong:
            wrong._store({'return_check': check})

    def _adopt_results(self):
        """Hasil yang dibuat dari surat jalan sebelum barangnya dikirim menempel ke alatnya."""
        waiting = self.env['clickerp.calibration.result'].search([('unit_id', '=', False), ('picking_id', 'in', self.picking_id.ids), ('state', '!=', 'replaced')])
        for result in waiting:
            mates = self.search([('picking_id', '=', result.picking_id.id), ('product_id', '=', result.product_id.id), ('active', '=', True)])
            unit = mates.filtered(lambda u: result.serial and (u.serial or '').lower() == result.serial.lower())[:1] or mates.filtered(lambda u: not u.serial and not u.result_ids)[:1]
            if not unit:
                continue
            unit = unit._singles()[:1]
            result._attach(unit)
