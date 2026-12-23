from collections import defaultdict
from datetime import date, datetime, timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import format_date

PERIODS = {'day': 'Hari', 'week': 'Minggu', 'month': 'Bulan'}
OPEN_MOVE_STATES = ('waiting', 'confirmed', 'partially_available', 'assigned')


def _period_start(d, period):
    if period == 'week':
        return d - timedelta(days=d.weekday())
    if period == 'month':
        return d.replace(day=1)
    return d


def _next(d, period):
    if period == 'week':
        return d + timedelta(days=7)
    if period == 'month':
        return d + relativedelta(months=1)
    return d + timedelta(days=1)


class MpsLine(models.Model):
    _name = 'clickerp.mps.line'
    _description = 'Produk pada Jadwal Induk Produksi'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    product_id = fields.Many2one('product.product', 'Produk', required=True, domain=[('type', '=', 'consu')], index=True)
    uom_id = fields.Many2one(related='product_id.uom_id')
    warehouse_id = fields.Many2one('stock.warehouse', 'Gudang', required=True,
                                   default=lambda s: s.env['stock.warehouse'].search([('company_id', '=', s.env.company.id)], limit=1))
    company_id = fields.Many2one('res.company', related='warehouse_id.company_id', store=True)
    safety_stock = fields.Float('Stok Pengaman', digits='Product Unit')
    min_replenish = fields.Float('Minimum Replenish', digits='Product Unit', help='Usulan di bawah angka ini dibulatkan naik ke angka ini.')
    max_replenish = fields.Float('Maksimum Replenish', digits='Product Unit', help='0 = tanpa batas.')
    forecast_ids = fields.One2many('clickerp.mps.forecast', 'line_id')
    active = fields.Boolean(default=True)

    _product_wh_uniq = models.Constraint('unique(product_id, warehouse_id)', 'Produk ini sudah ada di jadwal induk untuk gudang tersebut.')

    @api.onchange('product_id', 'warehouse_id')
    def _onchange_product_reorder(self):
        """Stok pengaman kosong diisi dari batas minimum aturan pemesanan ulang yang sudah ada."""
        if self.product_id and self.warehouse_id and not self.safety_stock:
            rule = self.env['stock.warehouse.orderpoint'].search(
                [('product_id', '=', self.product_id.id), ('warehouse_id', '=', self.warehouse_id.id)], limit=1)
            self.safety_stock = rule.product_min_qty

    # ---------- rentang periode ----------
    @api.model
    def _periods(self, date_from, count, period):
        start = _period_start(date_from, period)
        out = []
        for _i in range(count):
            end = _next(start, period)
            out.append((start, end))
            start = end
        return out

    # ---------- perhitungan ----------
    def _moves_by_period(self, periods, incoming):
        """Jumlah gerakan stok terbuka per periode (masuk: pasokan terjadwal; keluar: kebutuhan aktual)."""
        self.ensure_one()
        wh = self.warehouse_id
        stock_loc = wh.lot_stock_id
        domain = [('product_id', '=', self.product_id.id), ('state', 'in', OPEN_MOVE_STATES),
                  ('date', '>=', datetime.combine(periods[0][0], datetime.min.time())),
                  ('date', '<', datetime.combine(periods[-1][1], datetime.min.time()))]
        inside = self.env['stock.location'].search([('id', 'child_of', stock_loc.id)]).ids
        if incoming:
            domain += [('location_dest_id', 'in', inside), ('location_id', 'not in', inside)]
        else:
            domain += [('location_id', 'in', inside), ('location_dest_id', 'not in', inside)]
        res = [0.0] * len(periods)
        for move in self.env['stock.move'].search(domain):
            qty = move.uom_id._compute_quantity(move.product_uom_qty, self.uom_id)
            d = move.date.date()
            for i, (s, e) in enumerate(periods):
                if s <= d < e:
                    res[i] += qty
                    break
        return res

    def _forecast_map(self, periods):
        self.ensure_one()
        fc = [0.0] * len(periods)
        manual = [None] * len(periods)
        done = [0.0] * len(periods)
        for rec in self.forecast_ids:
            for i, (s, e) in enumerate(periods):
                if s <= rec.date < e:
                    fc[i] += rec.forecast_qty
                    if rec.replenish_qty is not False and rec.replenish_set:
                        manual[i] = (manual[i] or 0.0) + rec.replenish_qty
                    done[i] += rec.done_qty
                    break
        return fc, manual, done

    @api.model
    def _levels(self, lines):
        """Tingkat BoM: produk yang menjadi komponen produk lain diproses setelah induknya."""
        products = lines.product_id
        children = defaultdict(set)  # induk -> komponen (yang juga ada di MPS)
        for line in lines:
            bom = self.env['mrp.bom']._bom_find(line.product_id, company_id=line.company_id.id, bom_type='normal')[line.product_id]
            for bl in bom.bom_line_ids:
                if bl.product_id in products:
                    children[line.product_id.id].add(bl.product_id.id)
        level = {p.id: 0 for p in products}
        for _ in range(len(products) + 1):
            changed = False
            for parent, comps in children.items():
                for c in comps:
                    if level[c] < level[parent] + 1 and level[parent] + 1 <= len(products):
                        level[c] = level[parent] + 1
                        changed = True
            if not changed:
                break
        return level

    @api.model
    def mps_get_data(self, date_from=None, count=12, period='week'):
        period = period if period in PERIODS else 'week'
        count = max(1, min(int(count or 12), 60))
        d0 = fields.Date.to_date(date_from) if date_from else fields.Date.context_today(self)
        periods = self._periods(d0, count, period)
        lines = self.search([])
        level = self._levels(lines)
        ordered = lines.sorted(lambda l: (level.get(l.product_id.id, 0), l.sequence, l.id))
        indirect = defaultdict(lambda: [0.0] * count)  # (produk, gudang) -> kebutuhan tidak langsung
        result = {}
        for line in ordered:
            fc, manual, done = line._forecast_map(periods)
            actual = line._moves_by_period(periods, incoming=False)
            supply = line._moves_by_period(periods, incoming=True)
            ind = indirect[(line.product_id.id, line.warehouse_id.id)]
            stock = line.product_id.with_context(warehouse_id=line.warehouse_id.id).qty_available
            inv = stock
            rows = []
            to_rep_eff = []
            for i, (s, e) in enumerate(periods):
                demand = max(fc[i], actual[i]) + ind[i]
                start_inv = inv
                suggested = max(0.0, demand + line.safety_stock - (start_inv + supply[i]))
                if suggested and line.min_replenish and suggested < line.min_replenish:
                    suggested = line.min_replenish
                if suggested and line.max_replenish and suggested > line.max_replenish:
                    suggested = line.max_replenish
                chosen = manual[i] if manual[i] is not None else suggested
                remaining = max(0.0, chosen - done[i])
                end_inv = start_inv + supply[i] + chosen - demand
                inv = end_inv
                to_rep_eff.append(remaining)
                rows.append({
                    'start': s.isoformat(), 'forecast': fc[i], 'actual': actual[i], 'indirect': ind[i],
                    'demand': demand, 'supply': supply[i], 'start_inv': start_inv, 'suggested': suggested,
                    'manual': manual[i], 'to_replenish': chosen, 'done': done[i], 'remaining': remaining,
                    'end_inv': end_inv, 'short': end_inv < line.safety_stock - 1e-9,
                })
            # kebutuhan tidak langsung untuk komponen
            bom = self.env['mrp.bom']._bom_find(line.product_id, company_id=line.company_id.id, bom_type='normal')[line.product_id]
            if bom:
                for bl in bom.bom_line_ids:
                    per_unit = bl.uom_id._compute_quantity(bl.product_qty, bl.product_id.uom_id) / (
                        bom.uom_id._compute_quantity(bom.product_qty, line.uom_id) or 1.0)
                    arr = indirect[(bl.product_id.id, line.warehouse_id.id)]
                    for i in range(count):
                        arr[i] += to_rep_eff[i] * per_unit
            result[line.id] = {
                'id': line.id, 'product': line.product_id.display_name, 'uom': line.uom_id.name,
                'warehouse': line.warehouse_id.name, 'safety_stock': line.safety_stock,
                'level': level.get(line.product_id.id, 0), 'rows': rows,
            }
        return {
            'period': period,
            'periods': [{'start': s.isoformat(), 'end': e.isoformat(), 'label': self._period_label(s, period)} for s, e in periods],
            'lines': [result[l.id] for l in ordered],
        }

    @api.model
    def _period_label(self, d, period):
        if period == 'month':
            return format_date(self.env, d, date_format='MMM yyyy')
        if period == 'week':
            return 'M' + d.strftime('%V') + ' · ' + d.strftime('%d/%m')
        return d.strftime('%d/%m')

    # ---------- aksi ----------
    def mps_set(self, start, field, value):
        """Simpan peramalan atau jumlah replenish manual pada periode yang dimulai `start`."""
        self.ensure_one()
        if field not in ('forecast_qty', 'replenish_qty'):
            raise UserError(self.env._('Kolom tidak dikenal.'))
        d = fields.Date.to_date(start)
        rec = self.forecast_ids.filtered(lambda r: r.date == d)[:1]
        vals = {field: value or 0.0}
        if field == 'replenish_qty':
            vals['replenish_set'] = value is not None and value != ''
            vals['replenish_qty'] = float(value) if vals['replenish_set'] else 0.0
        if rec:
            rec.write(vals)
        else:
            self.env['clickerp.mps.forecast'].create({'line_id': self.id, 'date': d, **vals})
        return True

    def mps_clear_manual(self, start):
        self.ensure_one()
        d = fields.Date.to_date(start)
        self.forecast_ids.filtered(lambda r: r.date == d).write({'replenish_set': False, 'replenish_qty': 0.0})
        return True

    @api.model
    def mps_replenish(self, line_ids=None, date_from=None, count=12, period='week', only_before=None):
        """Buat pasokan (MO/PO lewat aturan rute stok) untuk jumlah replenish yang tersisa."""
        data = self.mps_get_data(date_from, count, period)
        wanted = set(line_ids or [l['id'] for l in data['lines']])
        procurements, marks = [], []
        Procurement = self.env['stock.rule'].Procurement
        for ldata in data['lines']:
            if ldata['id'] not in wanted:
                continue
            line = self.browse(ldata['id'])
            for row in ldata['rows']:
                if row['remaining'] <= 1e-9:
                    continue
                start = fields.Date.to_date(row['start'])
                if only_before and start >= fields.Date.to_date(only_before):
                    continue
                when = datetime.combine(max(start, fields.Date.context_today(self)), datetime.min.time()) + timedelta(hours=8)
                procurements.append(Procurement(
                    line.product_id, row['remaining'], line.uom_id, line.warehouse_id.lot_stock_id,
                    self.env._('MPS %s', line.product_id.display_name), self.env._('MPS'), line.company_id,
                    {'date_planned': when, 'warehouse_id': line.warehouse_id, 'date_deadline': when}))
                marks.append((line, start, row['remaining']))
        if not procurements:
            return 0
        self.env['stock.rule'].run(procurements)
        for line, start, qty in marks:
            rec = line.forecast_ids.filtered(lambda r: r.date == start)[:1]
            if rec:
                rec.done_qty += qty
            else:
                self.env['clickerp.mps.forecast'].create({'line_id': line.id, 'date': start, 'done_qty': qty})
        return len(procurements)


class MpsForecast(models.Model):
    _name = 'clickerp.mps.forecast'
    _description = 'Peramalan & Replenish per Periode'

    line_id = fields.Many2one('clickerp.mps.line', required=True, ondelete='cascade', index=True)
    date = fields.Date('Awal Periode', required=True)
    forecast_qty = fields.Float('Peramalan', digits='Product Unit')
    replenish_qty = fields.Float('Replenish Manual', digits='Product Unit')
    replenish_set = fields.Boolean('Replenish Diisi Manual')
    done_qty = fields.Float('Sudah Di-replenish', digits='Product Unit')

    _line_date_uniq = models.Constraint('unique(line_id, date)', 'Hanya satu catatan per produk per tanggal periode.')
