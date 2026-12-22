"""Rentang waktu dashboard: periode berjalan, periode pembanding, dan pembagian titik grafik."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.fields import Domain

PERIODS = [('7d', '7 hari terakhir'), ('30d', '30 hari terakhir'), ('month', 'Bulan ini'),
           ('quarter', 'Kuartal ini'), ('year', 'Tahun ini')]
MAX_DAYS = 1096
BULAN = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']


def tgl(d, tahun=False):
    return f'{d.day} {BULAN[d.month - 1]}' + (f' {d.year}' if tahun else '')


class Period:
    """`month`/`quarter`/`year` = dari awal periode sampai hari ini, dibandingkan dengan jumlah hari yang sama
    pada bulan/kuartal/tahun sebelumnya. Rentang lain dibandingkan dengan rentang sama panjang tepat sebelumnya."""

    def __init__(self, env, key='month', date_from=None, date_to=None):
        self.env = env
        self.tz = ZoneInfo(env.user.tz or 'UTC')
        self.today = today = fields.Date.context_today(env.user)
        shift = None
        if key == 'custom':
            start, end = self._custom(date_from, date_to)
        elif key == '7d':
            start, end = today - timedelta(days=6), today
        elif key == '30d':
            start, end = today - timedelta(days=29), today
        elif key == 'quarter':
            start, end, shift = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1), today, relativedelta(months=3)
        elif key == 'year':
            start, end, shift = date(today.year, 1, 1), today, relativedelta(years=1)
        elif key == 'month':
            start, end, shift = today.replace(day=1), today, relativedelta(months=1)
        else:
            raise UserError(env._('Rentang waktu tidak dikenal.'))
        self.key, self.start, self.end = key, start, end
        if shift:
            self.prev_start = start - shift
            # bulan lalu bisa lebih pendek: pembanding tidak boleh menyeberang ke periode berjalan
            self.prev_end = min(end - shift, start - timedelta(days=1))
        else:
            self.prev_end = start - timedelta(days=1)
            self.prev_start = self.prev_end - (end - start)
        self.days = (end - start).days + 1
        self.bucket = 'day' if self.days <= 31 else 'week' if self.days <= 120 else 'month'

    def _custom(self, date_from, date_to):
        try:
            start, end = fields.Date.to_date(date_from), fields.Date.to_date(date_to)
        except (TypeError, ValueError):
            start = end = None
        if not start or not end:
            raise UserError(self.env._('Isi tanggal mulai dan tanggal akhir.'))
        if start > end:
            raise UserError(self.env._('Tanggal mulai harus sebelum tanggal akhir.'))
        if (end - start).days >= MAX_DAYS:
            raise UserError(self.env._('Rentang paling panjang 3 tahun. Persempit tanggalnya.'))
        return start, end

    # ---- domain
    def _utc(self, day):
        """Tengah malam waktu pengguna, dalam UTC (cara Odoo menyimpan Datetime)."""
        return datetime.combine(day, time.min, self.tz).astimezone(ZoneInfo('UTC')).replace(tzinfo=None)

    def between(self, model, fname, start, end):
        """Domain start..end (inklusif, menurut zona waktu pengguna) untuk field Date maupun Datetime."""
        if self.env[model]._fields[fname].type == 'date':
            return [(fname, '>=', fields.Date.to_string(start)), (fname, '<=', fields.Date.to_string(end))]
        return [(fname, '>=', fields.Datetime.to_string(self._utc(start))),
                (fname, '<', fields.Datetime.to_string(self._utc(end + timedelta(days=1))))]

    def current(self, model, fname):
        return self.between(model, fname, self.start, self.end)

    def previous(self, model, fname):
        return self.between(model, fname, self.prev_start, self.prev_end)

    # ---- titik grafik
    def _index(self, day, start):
        if self.bucket == 'month':
            return (day.year - start.year) * 12 + day.month - start.month
        return (day - start).days // (7 if self.bucket == 'week' else 1)

    @property
    def size(self):
        return self._index(self.end, self.start) + 1

    def labels(self):
        """[{label pendek, judul tooltip, tanggal awal & akhir, judul pembanding}] untuk tiap titik."""
        return [{'label': self._short(i, self.start), 'title': self._long(i, self.start, self.end),
                 'prev_title': self._long(i, self.prev_start, self.prev_end)} for i in range(self.size)]

    def _span(self, i, start, end):
        if self.bucket == 'month':
            first = max(start.replace(day=1) + relativedelta(months=i), start)
            last = first.replace(day=1) + relativedelta(months=1, days=-1)
        else:
            step = 7 if self.bucket == 'week' else 1
            first = start + timedelta(days=i * step)
            last = first + timedelta(days=step - 1)
        return first, min(last, end)

    def _short(self, i, start):
        first = self._span(i, start, self.end)[0]
        return f'{BULAN[first.month - 1]} {first.year % 100:02d}' if self.bucket == 'month' else tgl(first)

    def _long(self, i, start, end):
        first, last = self._span(i, start, end)
        if first > end:
            return ''
        return tgl(first, True) if first == last else f'{tgl(first)} – {tgl(last, True)}'

    def series(self, model, domain, fname, measure='__count'):
        """Satu kueri untuk periode berjalan dan pembanding. Mengembalikan (titik, titik pembanding, total, total pembanding)."""
        size = self.size
        cur, prev = [0.0] * size, [0.0] * size
        both = Domain(self.current(model, fname)) | Domain(self.previous(model, fname))
        records = self.env[model].with_context(tz=self.tz.key)
        total = prev_total = 0.0
        for day, value in records._read_group(Domain(domain) & both, [f'{fname}:day'], [measure]):
            day = day.date() if isinstance(day, datetime) else day
            value = value or 0.0
            if day >= self.start:
                cur[self._index(day, self.start)] += value
                total += value
            else:
                prev_total += value
                i = self._index(day, self.prev_start)
                if i < size:
                    prev[i] += value
        return cur, prev, total, prev_total

    def describe(self):
        return {'key': self.key, 'start': fields.Date.to_string(self.start), 'end': fields.Date.to_string(self.end),
                'label': f'{tgl(self.start, self.start.year != self.end.year)} – {tgl(self.end, True)}',
                'prev_label': f'{tgl(self.prev_start, self.prev_start.year != self.prev_end.year)} – {tgl(self.prev_end, True)}'}


def change(current, previous):
    """Perubahan persen; None bila pembandingnya nol (tidak bisa dihitung, jadi tidak ditampilkan sebagai angka)."""
    if not previous:
        return None
    return round((current - previous) * 100.0 / abs(previous), 1)
