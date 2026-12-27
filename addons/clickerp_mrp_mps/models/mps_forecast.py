"""Usulan peramalan: rata-rata barang yang terkirim ke pelanggan pada periode lalu, dikurangi yang diretur.
Hitungannya pasti dan bisa diulang. Angka yang diketik orang tidak pernah ditimpa."""
from datetime import datetime, timedelta, timezone

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools import float_round

from .mps import PERIODS, _next, _period_start

HISTORY = {'day': 28, 'week': 12, 'month': 6}       # bawaan: berapa periode lalu yang dirata-rata
HISTORY_MAX = 60


def _back(day, period, count):
    if period == 'month':
        return day - relativedelta(months=count)
    return day - timedelta(days=count * (7 if period == 'week' else 1))


class MpsForecast(models.Model):
    _inherit = 'clickerp.mps.forecast'

    forecast_source = fields.Selection([('manual', 'Diisi Orang'), ('average', 'Rata-rata Penjualan')], 'Asal Peramalan')

    def _typed(self):
        """Angka dari sebelum asalnya dicatat dianggap diketik orang."""
        self.ensure_one()
        return self.forecast_source == 'manual' or (not self.forecast_source and bool(self.forecast_qty))


class MpsLine(models.Model):
    _inherit = 'clickerp.mps.line'

    def mps_set(self, start, field, value):
        result = super().mps_set(start, field, value)
        if field == 'forecast_qty':
            day = fields.Date.to_date(start)
            # Sel yang dikosongkan boleh diisi usulan lagi; angka nol yang diketik tetap berarti nol.
            self.forecast_ids.filtered(lambda r: r.date == day).forecast_source = False if value is None or value is False or value == '' else 'manual'
        return result

    def _mps_midnight(self, day):
        return datetime.combine(day, datetime.min.time(), tzinfo=self.env.tz).astimezone(timezone.utc).replace(tzinfo=None)

    def _mps_deliveries(self, since=None, until=None, limit=None):
        """[(tanggal, jumlah)] yang keluar dari gudang ini ke pelanggan; retur pelanggan bernilai negatif."""
        self.ensure_one()
        inside = self.warehouse_id.view_location_id.id
        base = Domain('product_id', '=', self.product_id.id) & Domain('state', '=', 'done')
        if since:
            base &= Domain('date', '>=', self._mps_midnight(since))
        if until:
            base &= Domain('date', '<', self._mps_midnight(until))
        Move = self.env['stock.move']
        out = Move.search(base & Domain('location_id', 'child_of', inside) & Domain('location_dest_id.usage', '=', 'customer'), order='date, id', limit=limit)
        back = Move if limit else Move.search(base & Domain('location_id.usage', '=', 'customer') & Domain('location_dest_id', 'child_of', inside))
        size = lambda move: move.uom_id._compute_quantity(move.quantity, self.uom_id)
        return [(self._day(m.date), size(m)) for m in out] + [(self._day(m.date), -size(m)) for m in back]

    def _mps_average(self, period, history):
        """Rata-rata per periode. Produk yang baru mulai dijual dibagi periode sejak penjualan pertamanya, bukan seluruh rentang."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        this = _period_start(today, period)
        result = {'periods': 0, 'sold': 0.0, 'average': 0.0, 'whole': True, 'running': 0.0}
        first = self._mps_deliveries(limit=1)
        if not first:
            return result
        begin = max(_back(this, period, history), _period_start(first[0][0], period))
        moves = self._mps_deliveries(since=begin)
        past = sum(qty for day, qty in moves if day < this)
        used, cursor = 0, begin
        while cursor < this:
            used, cursor = used + 1, _next(cursor, period)
        sold = max(0.0, past)
        result.update({
            'periods': used, 'sold': sold, 'average': sold / used if used else 0.0,
            'whole': all(float(qty).is_integer() for _day, qty in moves), 'running': max(0.0, sum(qty for day, qty in moves if day >= this))})
        return result

    def _mps_forecast_cells(self, periods, average):
        """({awal periode: usulan}, jumlah sel yang dipertahankan karena diisi orang).
        Pembulatannya berantai, jadi jumlah seluruh usulan tetap sama dengan rata-rata dikali banyaknya periode."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        digits = 0 if average['whole'] else self.env['decimal.precision'].precision_get('Product Unit')
        cells, kept, before, count = {}, 0, 0.0, 0
        for start, end in periods:
            if end <= today:
                continue
            count += 1
            total = float_round(average['average'] * count, precision_digits=digits)
            qty, before = float_round(total - before, precision_digits=digits), total
            if start <= today:      # yang sudah terkirim di periode berjalan tidak diramalkan lagi
                qty = max(0.0, qty - average['running'])
            if any(rec._typed() for rec in self.forecast_ids if start <= rec.date < end):
                kept += 1
            else:
                cells[start] = qty
        return cells, kept

    @api.model
    def _mps_forecast_range(self, date_from, count, period, history):
        period = period if period in PERIODS else 'week'
        begin = fields.Date.to_date(date_from) if date_from else fields.Date.context_today(self)
        try:
            history = int(history or HISTORY[period])
        except (TypeError, ValueError):
            history = 0
        if not 1 <= history <= HISTORY_MAX:
            raise UserError(self.env._('Isi jumlah periode lalu antara 1 dan %s.', HISTORY_MAX))
        return self._periods(begin, max(1, min(int(count or 12), 60)), period), period, history

    @api.model
    def mps_forecast_preview(self, date_from=None, count=12, period='week', history=None):
        """Usulan yang akan diisikan bila disetujui. Tidak menyimpan apa pun."""
        periods, period, history = self._mps_forecast_range(date_from, count, period, history)
        rows = []
        for line in self.search([]):
            average = line._mps_average(period, history)
            cells, kept = line._mps_forecast_cells(periods, average)
            problem = ''
            if not average['sold']:
                problem = self.env._('Belum ada penjualan di periode lalu.')
            elif not cells:
                problem = self.env._('Semua periodenya sudah diisi sendiri.')
            rows.append({
                'line_id': line.id, 'product': line.product_id.display_name, 'warehouse': line.warehouse_id.name, 'uom': line.uom_id.name,
                'periods': average['periods'], 'sold': average['sold'], 'average': average['average'],
                'fill': len(cells), 'kept': kept, 'total': sum(cells.values()), 'problem': problem, 'pick': not problem})
        return {'history': history, 'rows': rows}

    @api.model
    def mps_forecast_fill(self, line_ids, date_from=None, count=12, period='week', history=None):
        """Isi peramalan produk yang dicentang. Kembaliannya jumlah produk dan sel yang terisi."""
        lines = self.search([('id', 'in', line_ids or [])])
        if not lines:
            raise UserError(self.env._('Centang dulu produk yang akan diisi.'))
        periods, period, history = self._mps_forecast_range(date_from, count, period, history)
        filled = products = 0
        for line in lines:
            average = line._mps_average(period, history)
            if not average['sold']:
                continue
            cells, _kept = line._mps_forecast_cells(periods, average)
            line._mps_forecast_store(periods, cells)
            filled += len(cells)
            products += bool(cells)
        return {'products': products, 'cells': filled}

    @api.model
    def mps_forecast_clear(self, line_ids=None, date_from=None, count=12, period='week'):
        """Buang usulan yang tampil di layar. Angka yang diisi orang tetap."""
        periods, _period, _history = self._mps_forecast_range(date_from, count, period, 1)
        for line in self.search([('id', 'in', line_ids)] if line_ids else []):
            line._mps_forecast_store(periods, {})
        return True

    def _mps_forecast_store(self, periods, cells):
        self.ensure_one()
        first, last = periods[0][0], periods[-1][1]
        # Usulan lama di rentang ini dibuang dulu, termasuk yang dulu diisi per bulan lalu kini dilihat per minggu, supaya tidak terhitung dua kali.
        old = self.forecast_ids.filtered(lambda r: r.forecast_source == 'average' and first <= r.date < last)
        old.write({'forecast_qty': 0.0, 'forecast_source': False})
        have = {rec.date: rec for rec in self.forecast_ids}
        create = []
        for start, qty in cells.items():
            vals = {'forecast_qty': qty, 'forecast_source': 'average'}
            if start in have:
                have[start].write(vals)
            else:
                create.append({'line_id': self.id, 'date': start, **vals})
        self.env['clickerp.mps.forecast'].create(create)
