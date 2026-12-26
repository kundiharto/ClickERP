"""Membaca daftar hari libur yang ditempel dari surat keputusan atau lembar kerja."""
import re
from datetime import date, timedelta

MONTHS = ['januari', 'februari', 'maret', 'april', 'mei', 'juni', 'juli', 'agustus', 'september', 'oktober', 'november', 'desember']
_WORDY = re.compile(r'^\s*(?:(?:senin|selasa|rabu|kamis|jumat|sabtu|minggu)\s*,?\s*)?(\d{1,2}(?:\s*(?:-|–|,|dan|&|s\.?d\.?)\s*\d{1,2})*)\s+(' + '|'.join(MONTHS) + r')\s+(\d{4})\s*[;:,\t|-]*\s*(.*)$', re.I)
_PLAIN = re.compile(r'^\s*(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[/-]\d{1,2}[/-]\d{4})\s*[;:,\t|]*\s*(.*)$')


def _days(text):
    days, joined = [], False
    for token in re.findall(r'\d{1,2}|-|–|,|dan|&|s\.?d\.?', text, re.I):
        if token.isdigit():
            number = int(token)
            days += range(days[-1] + 1, number + 1) if joined and days else [number]
            joined = False
        else:
            joined = token not in (',', '&') and token.lower() != 'dan'
    return days


def read(text):
    """([(tanggal, nama, jenis)], [baris yang tidak terbaca]). Jenis: national | joint."""
    found, unread = {}, []
    for line in (text or '').splitlines():
        if not line.strip():
            continue
        try:
            wordy, plain = _WORDY.match(line), _PLAIN.match(line)
            if wordy:
                month, year, name = MONTHS.index(wordy[2].lower()) + 1, int(wordy[3]), wordy[4]
                dates = [date(year, month, day) for day in _days(wordy[1])]
            elif plain:
                numbers, name = [int(n) for n in re.split(r'[-/]', plain[1])], plain[2]
                dates = [date(*numbers) if numbers[0] > 31 else date(numbers[2], numbers[1], numbers[0])]
            else:
                raise ValueError
            name = name.strip(' ;,|\t"')
            if not name or not dates:
                raise ValueError
        except ValueError:
            unread.append(line.strip())
            continue
        for day in dates:
            found[day] = (name, 'joint' if 'cuti bersama' in name.lower() else 'national')
    return [(day, *found[day]) for day in sorted(found)], unread


def end_of_month(year, month):
    return date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
