"""Periode laporan menurut kalender Asia/Jakarta."""
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta

TZ_NAME = 'Asia/Jakarta'
TZ = ZoneInfo(TZ_NAME)
BULAN = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember']
ROMAWI = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII']
KINDS = [('month', 'Bulanan'), ('quarter', 'Kuartal'), ('year', 'Tahunan')]
SPAN = {'month': 1, 'quarter': 3, 'year': 12}


def local_date(moment):
    """Waktu UTC naif → tanggal Jakarta."""
    return moment.replace(tzinfo=UTC).astimezone(TZ).date()


def shift_months(day, months):
    return day + relativedelta(months=months)


def show_date(day):
    return f'{day.day} {BULAN[day.month - 1][:3]} {day.year}'


def date_range(first, last):
    if first == last:
        return show_date(first)
    if (first.year, first.month) == (last.year, last.month):
        return f'{first.day}–{show_date(last)}'
    return f'{show_date(first)} – {show_date(last)}'


class Period:
    """`number`: bulan 1–12, kuartal 1–4, atau 1 untuk tahunan. `end` tidak ikut dihitung."""

    def __init__(self, kind, year, number=1):
        year, number = int(year), int(number or 1)
        limit = {'month': 12, 'quarter': 4, 'year': 1}.get(kind)
        if not limit or not 1 <= number <= limit or not 2000 <= year <= 2100:
            raise ValueError('Periode tidak dikenal')
        self.kind, self.year, self.number = kind, year, number
        self.start = date(year, (number - 1) * SPAN[kind] + 1, 1)
        self.end = shift_months(self.start, SPAN[kind])

    @classmethod
    def containing(cls, day, kind='month'):
        return cls(kind, day.year, (day.month - 1) // SPAN[kind] + 1)

    @property
    def last_day(self):
        return self.end - timedelta(days=1)

    def cut(self, days):
        """Bagian awal periode sepanjang `days` hari, supaya periode berjalan dibanding dengan bagian yang sama."""
        part = Period(self.kind, self.year, self.number)
        part.end = min(self.end, self.start + timedelta(days=days))
        return part

    @property
    def full_end(self):
        return shift_months(self.start, SPAN[self.kind])

    def holds(self, day):
        return day is not None and self.start <= day < self.end

    @property
    def label(self):
        if self.end != self.full_end:
            return date_range(self.start, self.last_day)
        if self.kind == 'month':
            return f'{BULAN[self.number - 1]} {self.year}'
        return f'Kuartal {self.number} {self.year}' if self.kind == 'quarter' else f'Tahun {self.year}'

    @property
    def key(self):
        return f'{self.kind}-{self.year}-{self.number}'

    @property
    def months(self):
        return [Period.containing(shift_months(self.start, i)) for i in range(SPAN[self.kind])]

    def previous(self):
        return Period.containing(self.start - timedelta(days=1), self.kind)

    def last_year(self):
        return Period(self.kind, self.year - 1, self.number)

    def elapsed(self, today):
        """Bagian periode yang sudah berjalan, 0..1 sebagai (hari, seluruh hari)."""
        days = (self.end - self.start).days
        return max(0, min(days, (today - self.start).days + 1)), days

    def bounds_utc(self):
        def utc(day):
            return datetime(day.year, day.month, day.day, tzinfo=TZ).astimezone(UTC).replace(tzinfo=None)
        return utc(self.start), utc(self.end)
