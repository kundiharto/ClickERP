"""Membaca satu karyawan hari demi hari: jadwal, libur, cuti, dan absensinya. Dipakai slip gaji dan pemeriksaan harian."""
from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from ..lib import hours as H


class Day:
    """Keadaan satu hari kerja, belum ada hitungan uangnya."""
    __slots__ = ('date', 'version', 'policy', 'calendar', 'kind', 'scheduled', 'expected', 'on_leave', 'flexible', 'intervals', 'nearby', 'arrival',
                 'open', 'hours', 'exempt', 'late', 'absent')

    @property
    def present(self):
        return self.arrival is not None


class AttendanceReader:
    def __init__(self, company, employee, policies, cache=None):
        self.env = company.env
        self.company, self.employee, self.policies = company, employee.sudo(), policies
        self.tz = ZoneInfo(company.tz or 'UTC')
        self.cache = cache if cache is not None else {}

    # ---- waktu setempat
    def at(self, day, hour):
        """Waktu setempat pada jam desimal; jam 24 ke atas berarti hari berikutnya."""
        return datetime.combine(day, time.min, tzinfo=self.tz) + timedelta(hours=hour)

    def _utc(self, value):
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def _local(self, value):
        return value.replace(tzinfo=timezone.utc).astimezone(self.tz)

    # ---- jadwal
    def scheduled(self, calendar, day, leaves=False):
        key = (calendar.id, day, leaves)
        if key not in self.cache:
            if calendar._is_flexible():
                self.cache[key] = (calendar.hours_per_day or 8.0) if day.weekday() < 5 else 0.0
            else:
                self.cache[key] = calendar.with_company(self.company).get_work_hours_count(day, day, compute_leaves=leaves)
        return self.cache[key]

    def _public_holiday(self, calendar, day):
        key = ('holiday', calendar.id, day)
        if key not in self.cache:
            self.cache[key] = bool(self.env['resource.calendar.leaves'].sudo().search_count([
                ('resource_id', '=', False), ('calendar_id', 'in', (False, calendar.id)), ('company_id', 'in', (False, self.company.id)),
                ('date_from', '<=', self._utc(self.at(day, 12))), ('date_to', '>=', self._utc(self.at(day, 12)))], limit=1))
        return self.cache[key]

    def workdays(self, calendar, first, last):
        return sum(1 for i in range((last - first).days + 1) if self.scheduled(calendar, first + timedelta(days=i)))

    def is_shortest_day(self, calendar, day):
        """Libur jatuh pada hari kerja terpendek, misalnya Sabtu pada jadwal 6 hari."""
        monday = day - timedelta(days=day.weekday())
        week = [self.scheduled(calendar, monday + timedelta(days=i)) for i in range(7)]
        return bool(self.scheduled(calendar, day)) and self.scheduled(calendar, day) < max(week)

    # ---- absensi
    def _attendances(self, first, last):
        """{hari datang: [(mulai, selesai)]}.

        Aturan waktu bawaan memecah satu kehadiran menjadi beberapa baris, termasuk pada pukul 00.00. Semua potongnya ikut hari datang kehadiran asalnya,
        supaya yang sesudah tengah malam tidak terbaca sebagai kedatangan baru keesokan harinya."""
        Attendance = self.env['hr.attendance'].sudo()
        own = ('employee_id', '=', self.employee.id)
        rows = found = Attendance.search([own, ('check_in', '>=', self._utc(self.at(first, 0))), ('check_in', '<', self._utc(self.at(last, 24)))])
        while found:        # potongan yang jatuh sesudah rentang ini
            found = Attendance.search([own, ('source_attendance_id', 'in', found.ids)]) - rows
            rows |= found
        by_day = defaultdict(list)
        for row in rows.filtered(self._is_real).sorted('check_in'):
            source = row
            while source.source_attendance_id:
                source = source.source_attendance_id
            by_day[self._local(source.check_in).date()].append((self._local(row.check_in), self._local(row.check_out) if row.check_out else None))
        return by_day

    @staticmethod
    def _is_real(row):
        """Bukan yang ditolak, bukan catatan jam yang kurang, dan bukan penanda satu detik yang dibuat pendeteksi ketidakhadiran bawaan."""
        return row.state != 'refused' and row.time_rule_id.threshold_operator != 'less_than' and not row.in_mode == row.out_mode == 'technical'

    def read(self, first, last, extra_days=()):
        """{tanggal: Day} untuk hari yang punya kontrak dan kebijakan. `extra_days`: hari di luar rentang, untuk lembur susulan."""
        dates = sorted({first + timedelta(days=i) for i in range((last - first).days + 1)} | set(extra_days))
        if not dates:
            return {}
        begin, end = dates[0], dates[-1]
        versions = self.employee._get_versions_with_contract_overlap_with_period(begin, end)
        attendances = self._attendances(begin - timedelta(days=1), end + timedelta(days=1))
        leaves = self.env['hr.leave'].sudo().search([
            ('employee_id', '=', self.employee.id), ('state', '=', 'validate'),
            ('date_from', '<', self._utc(self.at(end, 24))), ('date_to', '>', self._utc(self.at(begin, 0)))])
        result = {}
        for date in dates:
            version = next((v for v in reversed(versions) if v.date_start <= date and (not v.date_end or date <= v.date_end)), None)
            policy = version and self.policies._pick(version, date)
            if policy:
                day = result[date] = self._read_day(date, version, policy, attendances.get(date, []), leaves)
                # Lembur sesudah 00.00 boleh diajukan dengan tanggal keesokan harinya, padahal kehadirannya milik hari sebelumnya.
                day.nearby = H.union([(a, b) for i in (-1, 0, 1) for a, b in attendances.get(date + timedelta(days=i), []) if b])
        return result

    def _read_day(self, date, version, policy, rows, leaves):
        day = Day()
        day.date, day.version, day.policy = date, version, policy
        day.calendar = calendar = version.resource_calendar_id or self.company.resource_calendar_id
        day.flexible = calendar._is_flexible()
        day.scheduled = self.scheduled(calendar, date)
        remaining = self.scheduled(calendar, date, leaves=True) if day.scheduled else 0.0
        if day.scheduled and remaining > 0.01:
            day.kind = 'workday'
        else:
            day.kind = 'holiday' if day.scheduled or self._public_holiday(calendar, date) else 'rest'
        start, stop = self._utc(self.at(date, 0)), self._utc(self.at(date, 24))
        today = leaves.filtered(lambda l: l.date_from < stop and l.date_to > start)
        day.on_leave = bool(today)
        for leave in today:
            if day.flexible:
                remaining = 0.0
                break
            remaining -= calendar.with_company(self.company).get_work_hours_count(max(leave.date_from, start), min(leave.date_to, stop), compute_leaves=True)
        day.expected = min(max(remaining, 0.0) / day.scheduled, 1.0) if day.scheduled else 0.0
        if day.expected < 0.01:
            day.expected = 0.0
        day.intervals = H.union([(a, b) for a, b in rows if b])
        day.open = any(b is None for a, b in rows)
        day.arrival = min((a for a, b in rows), default=None)
        day.hours = sum((b - a).total_seconds() for a, b in day.intervals) / 3600.0
        day.exempt = policy._is_exempt(version)
        checked = day.kind == 'workday' and not day.exempt and not day.flexible
        day.late = 0
        if checked and day.present and not day.on_leave:
            # Bila absensinya tercatat dalam beberapa potong, yang dilihat hanya datangnya.
            minutes = int((day.arrival - self.at(date, policy.work_start)).total_seconds() // 60)
            day.late = policy._late_minutes(min(minutes, int(day.scheduled * 60)))
        day.absent = day.expected if checked and not day.present and policy.absence_mode != 'none' else 0.0
        return day

    # ---- lembur
    def regular_hours(self, day):
        """Jam kerja biasa hari itu: (mulai, selesai), atau None pada hari istirahat dan libur."""
        if day.kind != 'workday':
            return None
        return self.at(day.date, day.policy.work_start), self.at(day.date, day.policy.work_start + day.scheduled + day.policy.break_hours)

    def outside_regular(self, day, start, stop):
        """Bagian dari rentang waktu ini yang berada di luar jam kerja biasa."""
        regular = self.regular_hours(day)
        if not regular:
            return [(start, stop)]
        parts = [(start, min(stop, regular[0])), (max(start, regular[1]), stop)]
        return [(a, b) for a, b in parts if a < b]

    def overtime_from_attendance(self, day):
        """Tanpa pengajuan, datang lebih awal tidak dihitung; yang dihitung hanya sesudah jam pulang."""
        regular = self.regular_hours(day)
        if not regular:
            return day.hours
        return H.overlap_hours(day.intervals, regular[1], self.at(day.date, 36))

    def overtime_from_requests(self, day, requests, trusted):
        """(jam disetujui, jam yang benar-benar dijalani). `trusted`: tidak wajib absen, atau kehadirannya sudah dipastikan HR."""
        approved = attended = 0.0
        for request in requests:
            for start, stop in self.outside_regular(day, *request._interval(self)):
                hours = (stop - start).total_seconds() / 3600.0
                approved += hours
                attended += hours if trusted else H.overlap_hours(day.nearby, start, stop)
        return approved, attended
