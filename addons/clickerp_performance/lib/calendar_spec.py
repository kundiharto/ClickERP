"""Jadwal kerja sebagai data beku → rentang kerja UTC.

Bentuk: {"tz": "Asia/Jakarta", "weekly": {"0": [[28800, 43200], …]}, "dated": {"2026-01-05": [[…]]}, "leaves": [["2026-01-01T00:00:00", "…"]]}
`weekly` memakai 0 = Senin dan detik sejak tengah malam waktu setempat; `leaves` dalam UTC. Jam dinding diubah ke UTC per rentang, jadi durasi
pada hari pergantian jam (DST) adalah durasi sebenarnya."""
import hashlib
import json
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from . import intervals

MAX_DAYS = 800


def digest(spec):
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()


def _utc(day, second, tz):
    local = datetime.combine(day, time.min) + timedelta(seconds=second)
    return local.replace(tzinfo=tz).astimezone(UTC).replace(tzinfo=None)


def windows(spec, start, end):
    """Rentang kerja di antara dua waktu UTC naif, sudah dikurangi libur."""
    if start >= end:
        return []
    tz = ZoneInfo(spec.get('tz') or 'UTC')
    weekly, dated = spec.get('weekly') or {}, spec.get('dated') or {}
    day = start.replace(tzinfo=UTC).astimezone(tz).date() - timedelta(days=1)
    last = end.replace(tzinfo=UTC).astimezone(tz).date()
    slots = []
    while day <= last:
        for a, b in [*weekly.get(str(day.weekday()), []), *dated.get(day.isoformat(), [])]:
            slots.append((_utc(day, a, tz), _utc(day, b, tz)))
        day += timedelta(days=1)
    leaves = [(datetime.fromisoformat(a), datetime.fromisoformat(b)) for a, b in spec.get('leaves') or []]
    return intervals.subtract(intervals.intersect(slots, [(start, end)]), leaves)


def series_windows(series, start, end):
    """`series`: [(berlaku_mulai, spec)] terurut. Setiap potongan waktu memakai jadwal yang berlaku saat itu."""
    out = []
    for index, (since, spec) in enumerate(series):
        until = series[index + 1][0] if index + 1 < len(series) else end
        begin = start if index == 0 else max(start, since)
        out += windows(spec, begin, min(end, until))
    return intervals.merge(out)


def add_seconds(series, start, amount):
    """Waktu saat `amount` detik kerja sejak `start` tercapai. None bila tidak tercapai dalam 800 hari (jadwal kosong)."""
    if amount <= 0:
        return start
    left, begin, step = amount, start, 14
    while (begin - start).days < MAX_DAYS:
        end = begin + timedelta(days=step)
        for a, b in series_windows(series, begin, end):
            size = (b - a).total_seconds()
            if size >= left:
                return a + timedelta(seconds=left)
            left -= size
        begin = end
    return None
