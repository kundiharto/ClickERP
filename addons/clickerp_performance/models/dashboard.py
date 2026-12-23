"""Isi layar Kinerja Kerja. Semua angka berasal dari hasil terhitung dan pekerjaan nyata, dibaca dengan hak pengguna sendiri.
Klien hanya menggambar bagian-bagian yang dikirim; tidak ada rumus di peramban."""
from collections import defaultdict
from datetime import UTC, timedelta
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.addons.clickerp_pi_core.models.util import pi_timezone
from odoo.exceptions import AccessError, UserError

from ..lib import scoring
from .kpi import CLASS_LABELS, QUALITY
from .sla import CAUSES, EVENTS, PHASES, WAITS

ORG = 'clickerp_performance.group_kpi_org'
TEAM = 'clickerp_performance.group_kpi_team'
TONES = {'healthy': 'mint', 'process_wait': 'blue', 'overload_risk': 'coral', 'coaching_needed': 'amber', 'insufficient_sample': 'neutral'}
ICONS = {'healthy': 'circle-check', 'process_wait': 'hourglass', 'overload_risk': 'triangle-alert', 'coaching_needed': 'handshake', 'insufficient_sample': 'circle-help'}
WAIT_TONES = {'active': 'violet', 'external': 'blue', 'approval': 'amber', 'handoff': 'coral', 'system': 'neutral'}
WAIT_LABELS = {'active': 'Dikerjakan', 'external': 'Pihak luar', 'approval': 'Persetujuan', 'handoff': 'Bagian lain', 'system': 'Sistem'}
FORMULAS = {
    'speed': 'Pekerjaan yang waktu aktifnya di dalam target ÷ semua pekerjaan yang dinilai. Waktu menunggu pelanggan, pemasok, atau persetujuan tidak dihitung.',
    'throughput': 'Usaha standar × kerumitan × porsi Anda, dibagi kapasitas × target pemakaian. Paling tinggi 100.',
    'quality': 'Rata-rata berbobot indikator kualitas di profil KPI, misalnya jarang dibuka lagi atau dikerjakan ulang.',
    'composite': 'Kecepatan, produktivitas, dan kualitas dikali bobotnya masing-masing. Ditahan bila datanya belum cukup.',
    'median': 'Separuh pekerjaan selesai lebih cepat dari angka ini (metode R-7).',
    'p90': 'Sembilan dari sepuluh pekerjaan selesai dalam waktu ini (metode R-7).',
    'wpi': 'Beban pekerjaan aktif ÷ kapasitas beberapa hari ke depan. Di atas 1 berarti lebih banyak pekerjaan daripada waktunya.',
    'waiting': 'Jam kerja yang habis untuk menunggu ÷ seluruh jam kerja proses.'}


def number(value, digits=0):
    text = f'{value:,.{digits}f}'
    return text.replace(',', '_').replace('.', ',').replace('_', '.')


def duration(seconds):
    if seconds is None:
        return 'Tidak tersedia'
    minutes = round(seconds / 60)
    hours, minutes = divmod(minutes, 60)
    return f'{number(hours)} j {minutes} m' if hours and minutes else f'{number(hours)} jam' if hours else f'{minutes} menit'


class WorkDashboard(models.AbstractModel):
    _name = 'clickerp.work.dashboard'
    _description = 'Layar Kinerja Kerja'

    @api.model
    def _pages(self):
        return {'my': self._page_my, 'team': self._page_team, 'member': self._page_member, 'overview': self._page_overview, 'departments': self._page_departments, 'radar': self._page_radar,
                'workload': self._page_workload, 'processes': self._page_processes, 'approvals': self._page_approvals, 'trends': self._page_trends, 'sla': self._page_sla}

    @api.model
    def get_page(self, page, params=None):
        params = params if isinstance(params, dict) else {}
        if not self.env.user._is_internal():
            raise AccessError(self.env._('Halaman ini hanya untuk pengguna internal.'))
        build = self._pages().get(page)
        if not build:
            raise UserError(self.env._('Halaman tidak dikenal.'))
        period = self._period(params.get('period_id'))
        data = build(period, params)
        if data.get('subtitle') and not data['subtitle'].endswith('.'):
            data['subtitle'] += '.'
        return {'page': page, 'subtitle': '', 'sections': [], 'period': {'id': period.id, 'name': period.name, 'state': dict(period._fields['state'].selection)[period.state], 'locked': period.state == 'locked'},
                'periods': [{'id': p.id, 'name': p.name} for p in self.env['clickerp.kpi.period'].sudo().search([('company_id', '=', self.env.company.id)], limit=24)],
                'computed_at': self._local(period.aggregated_at) if period.aggregated_at else None,
                'can_recompute': period.state != 'locked' and (self.env.user.has_group(ORG) or self.env.user.has_group('clickerp_performance.group_kpi_policies')), **data}

    @api.model
    def recompute(self, period_id=None):
        self._period(period_id).with_env(self.env).action_recompute()
        return True

    # ------------------------------------------------------------------ cakupan
    @api.model
    def _period(self, period_id=None):
        Period = self.env['clickerp.kpi.period'].sudo()
        if period_id:
            found = Period.search([('id', '=', int(period_id)), ('company_id', '=', self.env.company.id)])
            if not found:
                raise AccessError(self.env._('Periode tidak ditemukan.'))
            return found
        return Period._current(self.env.company)

    @api.model
    def _is_org(self):
        return self.env.user.has_group(ORG)

    @api.model
    def _employees(self):
        """Karyawan yang boleh dilihat di layar tim dan organisasi, diverifikasi dari struktur organisasi."""
        if self._is_org():
            return self.env['hr.employee'].sudo().search([('company_id', '=', self.env.company.id), ('user_id', '!=', False)])
        if not self.env.user.has_group(TEAM):
            raise AccessError(self.env._('Anda tidak berhak melihat kinerja tim.'))
        return self.env.user.work_team_employee_ids.sudo().filtered(lambda e: e.user_id and e.active and e.company_id == self.env.company)

    @api.model
    def _require_org(self):
        if not self._is_org():
            raise AccessError(self.env._('Anda tidak berhak melihat kinerja seluruh perusahaan.'))

    @api.model
    def _me(self):
        return self.env['clickerp.work.hours']._employee(self.env.user, self.env.company)

    def _snapshots(self, period, employees):
        rows = self.env['clickerp.kpi.snapshot'].sudo()._latest([('period_id', '=', period.id), ('scope', '=', 'employee'), ('employee_id', 'in', employees.ids)])
        return {s.employee_id: s for s in rows}

    def _open(self, domain):
        """Pekerjaan terbuka menurut hak pengguna (aturan akses), bukan sudo."""
        return self.env['clickerp.sla.instance'].search([('company_id', '=', self.env.company.id), ('is_open', '=', True), *domain])

    # ------------------------------------------------------------------ potongan tampilan
    def _local(self, value):
        tz = ZoneInfo(self.env.user.tz or str(pi_timezone(self.env)))
        return value.replace(tzinfo=UTC).astimezone(tz).strftime('%d/%m/%Y %H.%M') if value else ''

    @staticmethod
    def _score_tone(value, target):
        return 'neutral' if value is None else 'mint' if value >= target else 'amber' if value >= target * .75 else 'rose'

    def _cell(self, text, tone=None, action=None, bar=None):
        return {'text': text, 'tone': tone, 'action': action, 'bar': bar}

    def _score_cell(self, snapshot, name, target=80):
        value = snapshot._value(name) if snapshot else None
        return self._cell(number(value) if value is not None else 'Tidak tersedia', self._score_tone(value, target))

    @staticmethod
    def _to_member(employee):
        return {'page': 'member', 'params': {'employee_id': employee.id}}

    @staticmethod
    def _to_sla(instance):
        return {'page': 'sla', 'params': {'instance_id': instance.id}}

    def _stage(self, instance, text):
        """Kode status dokumen → tulisan yang dilihat pengguna di dokumennya."""
        Model = self.env.get(instance.res_model)
        labels = {'open': 'Terbuka', 'done': 'Selesai'}
        for name in ('state', 'status'):
            field = Model._fields.get(name) if Model is not None else None
            if field and field.type == 'selection':
                labels = dict(field._description_selection(self.env))
                break
        return ' → '.join(str(labels.get(part, part)) for part in (text or '').split(' → '))

    def _records(self, name, domain):
        return {'window': {'type': 'ir.actions.act_window', 'name': name, 'res_model': 'clickerp.sla.instance', 'views': [[False, 'list'], [False, 'form']], 'domain': domain}}

    def _score_cards(self, snapshot, previous=None):
        """Kartu nilai. Yang tidak tersedia ditulis apa adanya beserta alasannya."""
        raw = snapshot.raw or {}
        targets, cards = raw.get('targets') or {}, []
        why = {'speed': 'Belum ada pekerjaan yang dinilai.', 'throughput': 'Belum ada pekerjaan atau kapasitasnya nol.', 'quality': 'Belum ada pekerjaan selesai.',
               'composite': f'Baru {snapshot.sample} pekerjaan, minimal {(raw.get("limits") or {}).get("min_sample", 5)}.' if not raw.get('enough_sample') else 'Ada komponen tanpa data, jadi nilainya ditahan.'}
        meta = [('composite', 'Nilai gabungan', 'trophy'), ('speed', 'Kecepatan', 'clock'), ('throughput', 'Produktivitas', 'trending-up'), ('quality', 'Kualitas', 'shield-check')]
        weights = raw.get('weights') or {}
        for name, label, icon in meta:
            value, before = snapshot._value(name), previous._value(name) if previous else None
            target = targets.get(name) or 80
            note = why[name] if value is None else ''
            if value is not None and name in weights:
                note = f'Bobot {number(weights[name])}%'
            if value is not None and name == 'speed':
                note += f' · target {number(target)}'
            cards.append({'label': label, 'icon': icon, 'display': number(value) if value is not None else 'Tidak tersedia', 'missing': value is None, 'tone': self._score_tone(value, target),
                          'note': note, 'percent': value, 'formula': FORMULAS[name],
                          'change': None if value is None or before is None else {'value': round(value - before, 1), 'text': f'{number(abs(value - before), 1)} poin dari {previous.period_id.name}'}})
        return cards

    def _time_cards(self, snapshot):
        enough = snapshot.has_percentiles
        limit = ((snapshot.raw or {}).get('limits') or {}).get('min_sample', 5)
        note = '' if enough else f'Perlu minimal {limit} pekerjaan selesai.'
        cards = [{'label': label, 'icon': 'hourglass', 'display': duration(snapshot[field]) if enough else 'Tidak tersedia', 'missing': not enough, 'tone': 'violet' if enough else 'neutral', 'note': note, 'formula': FORMULAS[code]}
                 for code, label, field in (('median', 'Median waktu aktif', 'median_seconds'), ('p90', 'P90 waktu aktif', 'p90_seconds'))]
        waiting = (snapshot.raw or {}).get('waiting') or {}
        ratio = waiting.get('waiting_ratio')
        cards.append({'label': 'Rasio menunggu', 'icon': 'calendar-clock', 'display': f'{number(ratio * 100)}%' if ratio is not None else 'Tidak tersedia', 'missing': ratio is None, 'tone': 'blue' if ratio is not None else 'neutral',
                      'note': f'Luar {number((waiting.get("external_ratio") or 0) * 100)}%, persetujuan {number((waiting.get("approval_ratio") or 0) * 100)}%' if ratio is not None else '', 'formula': FORMULAS['waiting']})
        return cards

    def _load_card(self, data):
        text = {'no_capacity': 'Kapasitas nol', 'idle': 'Tidak ada beban'}.get(data['wpi_status']) or f'{number(data["wpi"] * 100)}%'
        return {'label': 'Beban sekarang', 'icon': 'briefcase', 'display': text, 'missing': data['wpi'] is None, 'tone': 'rose' if data['overloaded'] else 'mint' if data['wpi'] is not None else 'neutral',
                'note': f'{duration(data["load"])} pekerjaan, {duration(data["capacity"])} tersedia dalam {data["horizon_days"]} hari', 'formula': FORMULAS['wpi']}

    def _work_table(self, title, instances, empty, who=False, hint=''):
        rows = []
        for i in instances:
            tone = 'rose' if i.breached else 'amber' if i.warned_at else 'mint'
            rows.append([self._cell(i.res_name or '-', action=self._to_sla(i)), i.process_id.name, *([i.credited_user_id.sudo().name or 'Belum ada'] if who else []),
                         self._cell(dict(PHASES)[i.phase], WAIT_TONES.get(i.phase, 'mint')), self._cell(f'{i.progress_percent}%', tone, bar=min(i.progress_percent, 100)),
                         self._local(i.due_at) if i.due_at else 'Sedang menunggu' if i.is_open else self._local(i.done_at)])
        return {'type': 'table', 'title': title, 'hint': hint, 'columns': ['Dokumen', 'Proses', *(['Pelaksana'] if who else []), 'Keadaan', 'Waktu terpakai', 'Batas waktu'], 'rows': rows, 'empty': empty}

    def _trend(self, title, snapshots):
        ordered = snapshots.sorted('date_from')
        names = [('speed', 'Kecepatan', 1), ('throughput', 'Produktivitas', 3), ('quality', 'Kualitas', 4)]
        return {'type': 'trend', 'title': title, 'hint': 'Periode tanpa data dibiarkan kosong, bukan nol.', 'labels': [s.period_id.name for s in ordered], 'empty': 'Tren muncul setelah ada hasil periode.',
                'series': [{'name': label, 'color': color, 'values': [s._value(name) for s in ordered]} for name, label, color in names] if ordered else []}

    def _history(self, domain, limit=12):
        return self.env['clickerp.kpi.snapshot'].sudo()._latest([('company_id', '=', self.env.company.id), *domain])[:limit]

    def _stack(self, title, items, hint=''):
        """items: [(label, {jenis: detik}, tindakan)]"""
        rows = []
        for label, parts, action in items:
            total = sum(parts.values())
            if total:
                rows.append({'label': label, 'total': duration(total), 'action': action, 'parts': [{'label': WAIT_LABELS[k], 'tone': WAIT_TONES[k], 'percent': round(100 * v / total, 1), 'display': duration(v)} for k, v in parts.items() if v]})
        return {'type': 'stack', 'title': title, 'hint': hint, 'rows': rows, 'legend': [{'label': WAIT_LABELS[k], 'tone': WAIT_TONES[k]} for k in WAIT_LABELS], 'empty': 'Belum ada pekerjaan selesai pada periode ini.'}

    def _integration(self):
        status = self.env['clickerp.omni.sync']._status()
        return {'type': 'notice', 'tone': 'mint' if status['state'] == 'ok' else 'neutral', 'icon': 'message-circle',
                'text': f'Metrik OmniCRM: {status["label"]}' + ('' if status['state'] == 'ok' else ' Nilai lain tetap dihitung; yang ini tidak dianggap nol.')}

    # ------------------------------------------------------------------ halaman orang
    def _person(self, employee, period, own):
        snapshot = self._snapshots(period, employee).get(employee)
        load = self.env['clickerp.work.capacity.service']._pressure(employee)
        sections = []
        if snapshot:
            code = snapshot.primary_classification
            before = self._snapshots(period._previous(), employee).get(employee) if period._previous() else None
            secondary = [dict(CLASS_LABELS)[c] for c in (snapshot.secondary_signals or '').split(',') if c]
            sections += [{'type': 'notice', 'tone': TONES[code], 'icon': ICONS[code], 'title': dict(CLASS_LABELS)[code], 'text': snapshot.classification_reason + (f' Tanda lain: {", ".join(secondary)}.' if secondary else '')},
                         {'type': 'cards', 'items': self._score_cards(snapshot, before)}, {'type': 'cards', 'items': [*self._time_cards(snapshot), self._load_card(load)]}]
        else:
            sections += [{'type': 'notice', 'tone': 'neutral', 'icon': 'info', 'text': 'Belum ada hasil untuk periode ini. Hasil dihitung otomatis tiap jam dari dokumen yang dikerjakan.'}, {'type': 'cards', 'items': [self._load_card(load)]}]
        mine = self._open([('credited_user_id', '=', employee.user_id.id)])
        urgent = mine.sorted(lambda i: (not i.breached, -i.progress_percent, i.id))[:15]
        sections.append(self._work_table('Perlu perhatian' if own else 'Pekerjaan berjalan', urgent, 'Tidak ada pekerjaan terbuka.', hint='Diurutkan dari yang paling dekat atau melewati target.'))
        if snapshot:
            raw = snapshot.raw or {}
            labels = dict(QUALITY)
            lines = [[labels[line['code']], self._cell(f'{number(line["rate"] * 100, 1)}%' if line['rate'] is not None else 'Tidak tersedia'), self._cell(number(line['score']) if line['score'] is not None else 'Tidak dihitung', self._score_tone(line['score'], 80)), number(line['weight'], 1)]
                     for line in raw.get('quality_lines') or []]
            sections.append({'type': 'table', 'title': 'Dari mana nilai kualitas', 'columns': ['Indikator', 'Angka', 'Nilai', 'Bobot'], 'rows': lines, 'empty': 'Belum ada indikator.'})
            evidence = self.env['clickerp.sla.instance'].search([('id', 'in', raw.get('instances') or [])], order='done_at desc', limit=30)
            sections.append({**self._work_table('Bukti', evidence, 'Belum ada pekerjaan pada periode ini.', hint=f'{snapshot.sample} pekerjaan masuk hitungan. Aturan: {snapshot.classification_policy_version}.'),
                             'action': {**self._records('Bukti Kinerja', [('id', 'in', raw.get('instances') or [])]), 'label': 'Lihat semua'}})
        sections.append(self._trend('Riwayat', self._history([('scope', '=', 'employee'), ('employee_id', '=', employee.id)])))
        return sections

    def _page_my(self, period, params):
        employee = self._me()
        if not employee:
            return {'title': 'Kinerja Saya', 'sections': [{'type': 'notice', 'tone': 'neutral', 'icon': 'info', 'text': 'Akun Anda belum terhubung ke data karyawan. Minta bagian SDM mengisi “Pengguna” di data karyawan Anda.'}]}
        return {'title': 'Kinerja Saya', 'subtitle': 'Dihitung dari dokumen yang Anda kerjakan. Bukan satu-satunya dasar penilaian.', 'sections': self._person(employee, period, True)}

    def _page_member(self, period, params):
        employee = self.env['hr.employee'].sudo().browse(int(params.get('employee_id') or 0)).exists()
        if employee and employee == self._me():
            return self._page_my(period, params)
        if not employee or employee not in self._employees():
            raise AccessError(self.env._('Anda tidak berhak melihat kinerja karyawan ini.'))
        return {'title': employee.name, 'subtitle': ' · '.join(filter(None, [employee.job_id.name, employee.department_id.name])), 'back': 'team', 'sections': self._person(employee, period, False)}

    def _page_team(self, period, params):
        employees = self._employees()
        snapshots, service = self._snapshots(period, employees), self.env['clickerp.work.capacity.service']
        loads = {e: service._pressure(e) for e in employees}
        waiting = defaultdict(int)
        for instance in self._open([('process_code', '=', 'approval'), ('credited_user_id', 'in', employees.user_id.ids)]):
            waiting[instance.credited_user_id.id] += 1
        rows = []
        for employee in employees.sorted(lambda e: (e.department_id.name or '', e.name)):
            snapshot, load = snapshots.get(employee), loads[employee]
            code = snapshot.primary_classification if snapshot else 'insufficient_sample'
            rows.append([self._cell(employee.name, action=self._to_member(employee)), employee.department_id.name or '-', self._score_cell(snapshot, 'speed', ((snapshot.raw or {}).get('targets') or {}).get('speed', 80) if snapshot else 80),
                         self._score_cell(snapshot, 'throughput'), self._score_cell(snapshot, 'quality'),
                         self._cell(self._load_card(load)['display'], 'rose' if load['overloaded'] else 'mint', bar=min(round((load['wpi'] or 0) * 100), 100)),
                         self._cell(str(load['overdue']), 'rose' if load['overdue'] else None), str(waiting[employee.user_id.id]), self._cell(dict(CLASS_LABELS)[code], TONES[code])])
        overdue = self._open([('credited_user_id', 'in', employees.user_id.ids), ('breached', '=', True)])[:20]
        signals = [e for e in employees if e in snapshots and 'coaching_needed' in (snapshots[e].primary_classification, *(snapshots[e].secondary_signals or '').split(','))]
        sections = [{'type': 'cards', 'items': [
            {'label': 'Anggota', 'icon': 'users', 'display': str(len(employees)), 'tone': 'violet'},
            {'label': 'Beban berlebih', 'icon': 'triangle-alert', 'display': str(sum(l['overloaded'] for l in loads.values())), 'tone': 'coral' if any(l['overloaded'] for l in loads.values()) else 'mint'},
            {'label': 'Lewat target', 'icon': 'clock', 'display': str(sum(l['overdue'] for l in loads.values())), 'tone': 'rose' if any(l['overdue'] for l in loads.values()) else 'mint'},
            {'label': 'Persetujuan menunggu', 'icon': 'stamp', 'display': str(sum(waiting.values())), 'tone': 'amber' if waiting else 'mint'}]},
            {'type': 'table', 'title': 'Anggota tim', 'hint': 'Diurutkan menurut departemen dan nama, bukan peringkat. Klik nama untuk buktinya.', 'columns': ['Nama', 'Departemen', 'Kecepatan', 'Produktivitas', 'Kualitas', 'Beban', 'Lewat target', 'Persetujuan', 'Tanda'],
             'rows': rows, 'empty': 'Belum ada anggota tim yang punya akun pengguna.'},
            self._work_table('Pekerjaan lewat target', overdue, 'Tidak ada pekerjaan yang lewat target.', who=True)]
        if signals:
            sections.append({'type': 'table', 'title': 'Perlu pendampingan', 'hint': 'Periksa bebannya dulu sebelum menyimpulkan.', 'columns': ['Nama', 'Alasan', ''], 'empty': '',
                             'rows': [[self._cell(e.name, action=self._to_member(e)), snapshots[e].classification_reason,
                                       self._cell('Buat catatan', action={'window': {'type': 'ir.actions.act_window', 'name': 'Catatan Pendampingan', 'res_model': 'clickerp.coaching.note', 'views': [[False, 'form']], 'context': {'default_employee_id': e.id, 'default_snapshot_id': snapshots[e].id}}})] for e in signals]})
        return {'title': 'Kinerja Tim', 'subtitle': 'Seluruh perusahaan' if self._is_org() else 'Bawahan langsung dan tidak langsung', 'sections': sections}

    # ------------------------------------------------------------------ halaman organisasi
    def _group_snapshot(self, period, scope, department=None):
        return self.env['clickerp.kpi.snapshot'].sudo()._latest([('period_id', '=', period.id), ('scope', '=', scope), ('department_id', '=', department.id if department else False)])[:1]

    def _process_rows(self, period):
        return self.env['clickerp.process.snapshot'].sudo().search([('period_id', '=', period.id)])

    @staticmethod
    def _parts(rows):
        return {'active': sum(rows.mapped('active_seconds')), **{k: sum(rows.mapped(f'{k}_seconds')) for k in WAITS}}

    def _page_overview(self, period, params):
        self._require_org()
        company = self._group_snapshot(period, 'company')
        previous = self._group_snapshot(period._previous(), 'company') if period._previous() else None
        people = self.env['clickerp.kpi.snapshot'].sudo()._latest([('period_id', '=', period.id), ('scope', '=', 'employee')])
        processes = self._process_rows(period)
        done, late = sum(processes.mapped('done_count')), sum(processes.mapped('late_count'))
        sections = []
        if company:
            sla = scoring.ratio(done - late, done)
            sections.append({'type': 'cards', 'items': [
                {'label': 'SLA perusahaan', 'icon': 'shield-check', 'display': f'{number(sla * 100)}%' if sla is not None else 'Tidak tersedia', 'missing': sla is None, 'percent': sla * 100 if sla is not None else None,
                 'tone': self._score_tone(sla * 100 if sla is not None else None, 80), 'note': f'{number(done - late)} dari {number(done)} pekerjaan selesai tepat waktu', 'formula': FORMULAS['speed']}, *self._score_cards(company, previous)]})
        else:
            sections.append({'type': 'notice', 'tone': 'neutral', 'icon': 'info', 'text': 'Belum ada hasil untuk periode ini. Klik “Hitung ulang”, atau tunggu penghitungan otomatis tiap jam.'})
        counts = [(c, label, len(people.filtered(lambda s, c=c: s.primary_classification == c))) for c, label in CLASS_LABELS]
        sections += [
            {'type': 'bars', 'title': 'Ringkasan hambatan', 'half': True, 'items': [{'label': label, 'value': n, 'display': f'{n} orang', 'tone': TONES[c], 'action': {'page': 'radar', 'params': {}}} for c, label, n in counts], 'empty': 'Belum ada data.'},
            {'type': 'bars', 'title': 'Kecepatan per departemen', 'half': True, 'max': 100, 'items': self._department_bars(period), 'empty': 'Belum ada departemen dengan hasil.', 'hint': 'Bukan peringkat: setiap departemen punya proses dan target berbeda.'},
            self._stack('Ke mana waktu proses habis', [('Semua proses', self._parts(processes), {'page': 'processes', 'params': {}})])]
        sections += [{**self._workload_bars(self._employees()), 'half': True}, {**self._aging(self._open([('process_code', '=', 'approval')])), 'half': True}]
        sections += [self._trend('Tren kinerja', self._history([('scope', '=', 'company')])), self._forecast(self._employees()), self._integration()]
        return {'title': 'Ringkasan Kinerja', 'subtitle': self.env.company.name, 'sections': sections}

    def _department_bars(self, period):
        rows = self.env['clickerp.kpi.snapshot'].sudo()._latest([('period_id', '=', period.id), ('scope', '=', 'department')]).sorted(lambda s: s.department_id.name)
        return [{'label': s.department_id.name, 'value': s._value('speed') or 0, 'display': number(s.speed) if s.has_speed else 'Tidak tersedia', 'tone': self._score_tone(s._value('speed'), ((s.raw or {}).get('targets') or {}).get('speed', 80))} for s in rows]

    def _page_departments(self, period, params):
        self._require_org()
        rows = self.env['clickerp.kpi.snapshot'].sudo()._latest([('period_id', '=', period.id), ('scope', '=', 'department')]).sorted(lambda s: s.department_id.name)
        processes = self._process_rows(period)
        table = [[self._cell(s.department_id.complete_name or s.department_id.name, action=self._records(s.department_id.name, [('id', 'in', (s.raw or {}).get('instances') or [])])), str(s.sample), self._score_cell(s, 'speed'), self._score_cell(s, 'throughput'), self._score_cell(s, 'quality'), self._score_cell(s, 'composite'),
                  f'{number(s.wpi * 100)}%' if s.wpi_status == 'ok' else dict(s._fields['wpi_status'].selection)[s.wpi_status], self._cell(dict(CLASS_LABELS)[s.primary_classification], TONES[s.primary_classification])] for s in rows]
        return {'title': 'Kinerja Departemen', 'subtitle': 'Menurut abjad. Proses tiap departemen berbeda, jadi angkanya tidak untuk diperingkatkan.', 'sections': [
            {'type': 'table', 'title': 'Hasil departemen', 'columns': ['Departemen', 'Pekerjaan', 'Kecepatan', 'Produktivitas', 'Kualitas', 'Gabungan', 'Beban', 'Tanda'], 'rows': table, 'empty': 'Belum ada hasil departemen pada periode ini.'},
            self._stack('Waktu kerja per departemen', [(d.name or 'Tanpa departemen', self._parts(processes.filtered(lambda p, d=d: p.department_id == d)), None) for d in [*processes.department_id, self.env['hr.department']]])]}

    def _page_radar(self, period, params):
        employees = self._employees()
        snapshots = self._snapshots(period, employees)
        clusters = []
        for code, label in [CLASS_LABELS[i] for i in (2, 1, 3, 4, 0)]:
            people = [{'name': e.name, 'department': e.department_id.name or '', 'reason': s.classification_reason, 'action': self._to_member(e), 'signals': ', '.join(dict(CLASS_LABELS)[c] for c in (s.secondary_signals or '').split(',') if c)}
                      for e, s in sorted(snapshots.items(), key=lambda x: x[0].name) if s.primary_classification == code]
            clusters.append({'code': code, 'label': label, 'tone': TONES[code], 'icon': ICONS[code], 'people': people})
        items = self.env['clickerp.sla.instance'].search([('company_id', '=', self.env.company.id), ('credited_user_id', 'in', employees.user_id.ids), ('process_late', '=', True), '|', ('is_open', '=', True), '&', ('done_at', '>=', period._bounds()[0]), ('done_at', '<', period._bounds()[1])])
        causes = [{'label': label, 'value': len(found), 'display': f'{len(found)} pekerjaan', 'tone': WAIT_TONES.get(code, 'rose' if code == 'overload' else 'violet'), 'action': self._records(f'Terlambat: {label}', [('id', 'in', found.ids)])}
                  for code, label in CAUSES if (found := items.filtered(lambda i, c=code: i.delay_cause == c))]
        return {'title': 'Peta Hambatan', 'subtitle': 'Penyebabnya dulu, baru orangnya.', 'sections': [
            {'type': 'clusters', 'items': clusters}, {'type': 'bars', 'title': 'Penyebab terlambat', 'items': causes, 'empty': 'Tidak ada proses yang terlambat.', 'hint': 'Klik untuk melihat dokumennya.'}]}

    def _workload_bars(self, employees):
        service, items = self.env['clickerp.work.capacity.service'], []
        for employee in employees.sorted('name'):
            data = service._pressure(employee)
            if data['load'] or data['capacity']:
                card = self._load_card(data)
                items.append({'label': employee.name, 'value': (data['wpi'] or 0) * 100, 'display': card['display'], 'tone': card['tone'], 'note': card['note'], 'action': self._to_member(employee), 'over': data['overloaded']})
        return {'type': 'bars', 'title': 'Beban dibanding kapasitas', 'items': items, 'mark': 100, 'empty': 'Belum ada karyawan dengan akun pengguna.', 'hint': 'Garis tegak = kapasitas penuh.'}

    def _forecast(self, employees):
        """Prakiraan sederhana dan terbuka: beban terbuka sekarang dibanding kapasitas empat minggu ke depan. Pekerjaan baru belum termasuk."""
        now, service, rows = self.env['clickerp.work.hours']._now(), self.env['clickerp.work.capacity.service'], []
        backlog = sum(self.env['clickerp.sla.instance'].sudo().search([('credited_user_id', 'in', employees.user_id.ids), ('company_id', '=', self.env.company.id), ('is_open', '=', True), ('eligible', '=', True)]).mapped('effort_seconds'))
        for week in range(4):
            capacity = sum(service._available(e, now + timedelta(days=7 * week), now + timedelta(days=7 * (week + 1)))[0] for e in employees)
            used = min(backlog, capacity)
            rows.append({'label': f'{(now + timedelta(days=7 * week)).strftime("%d/%m")}–{(now + timedelta(days=7 * week + 6)).strftime("%d/%m")}', 'value': 100 * used / capacity if capacity else 0,
                         'display': f'{duration(used)} dari {duration(capacity)}' if capacity else 'Tidak ada kapasitas', 'tone': 'coral' if capacity and used == capacity else 'violet'})
            backlog -= used
        return {'type': 'bars', 'title': 'Prakiraan kapasitas empat minggu', 'max': 100, 'items': rows, 'empty': '', 'hint': 'Bila tidak ada pekerjaan baru. Cuti yang sudah disetujui sudah dikurangkan.' + (f' Sisa {duration(backlog)} belum tertampung.' if backlog else '')}

    def _page_workload(self, period, params):
        employees = self._employees()
        service = self.env['clickerp.work.capacity.service']
        loads = {e: service._pressure(e) for e in employees}
        capacity, load = sum(d['capacity'] for d in loads.values()), sum(d['load'] for d in loads.values())
        backlog = defaultdict(int)
        for instance in self._open([('credited_user_id', 'in', employees.user_id.ids)]):
            backlog[instance.process_id] += instance.effort_seconds
        free = sorted((e for e, d in loads.items() if d['wpi'] is not None and d['wpi'] < .7), key=lambda e: e.name)
        orphan = self._open([('credited_user_id', '=', False)])
        top = max(backlog.values(), default=0)
        return {'title': 'Beban Kerja', 'subtitle': 'Pekerjaan aktif dibanding jam yang tersedia. Cuti dan tugas luar sudah dikurangkan.', 'sections': [
            {'type': 'cards', 'items': [
                {'label': 'Pemakaian kapasitas', 'icon': 'chart-pie', 'display': f'{number(100 * load / capacity)}%' if capacity else 'Kapasitas nol', 'missing': not capacity, 'tone': 'violet', 'note': f'{duration(load)} dari {duration(capacity)}', 'formula': FORMULAS['wpi']},
                {'label': 'Beban berlebih', 'icon': 'triangle-alert', 'display': str(sum(d['overloaded'] for d in loads.values())), 'tone': 'coral' if any(d['overloaded'] for d in loads.values()) else 'mint', 'note': 'orang'},
                {'label': 'Masih longgar', 'icon': 'user-check', 'display': str(len(free)), 'tone': 'mint', 'note': ', '.join(e.name for e in free[:3])},
                {'label': 'Belum ada pelaksana', 'icon': 'user-plus', 'display': str(len(orphan)), 'tone': 'amber' if orphan else 'mint', 'action': self._records('Belum Ada Pelaksana', [('id', 'in', orphan.ids)])}]},
            self._workload_bars(employees),
            {'type': 'bars', 'title': 'Antrean berbobot per proses', 'half': True, 'items': [{'label': p.name, 'value': 100 * v / top if top else 0, 'display': duration(v), 'tone': 'violet', 'action': self._records(p.name, [('process_id', '=', p.id), ('is_open', '=', True), ('credited_user_id', 'in', employees.user_id.ids)])}
                                                                                      for p, v in sorted(backlog.items(), key=lambda x: -x[1])], 'empty': 'Tidak ada pekerjaan terbuka.', 'hint': 'Usaha standar × bobot kerumitan.'},
            {**self._forecast(employees), 'half': True}]}

    def _page_processes(self, period, params):
        self._require_org()
        rows = self._process_rows(period)
        table, stacks = [], []
        for process in rows.process_id.sorted('sequence'):
            mine = rows.filtered(lambda r, p=process: r.process_id == p)
            done = sum(mine.mapped('done_count'))
            single = mine if len(mine) == 1 else None
            start, end = period._bounds()
            action = self._records(process.name, [('process_id', '=', process.id), ('phase', '=', 'done'), ('done_at', '>=', fields.Datetime.to_string(start)), ('done_at', '<', fields.Datetime.to_string(end))])
            stacks.append((process.name, self._parts(mine), action))
            table.append([self._cell(process.name, action=action), str(done), self._cell(str(sum(mine.mapped('late_count'))), 'rose' if any(mine.mapped('late_count')) else None), self._cell(str(sum(mine.mapped('process_late_count'))), 'amber' if any(mine.mapped('process_late_count')) else None),
                          str(sum(mine.mapped('reopen_count'))), str(sum(mine.mapped('rework_count'))), str(sum(mine.mapped('rejection_count'))),
                          duration(single.median_seconds) if single and single.has_percentiles else 'Per departemen' if not single else 'Sampel kurang'])
        causes = defaultdict(int)
        for row in rows:
            for code, count in (row.causes or {}).items():
                causes[code] += count
        return {'title': 'Analisis Proses', 'subtitle': 'Membedakan pengerjaan, menunggu pihak luar, persetujuan, dan serah terima.', 'sections': [
            self._stack('Ke mana waktu tiap proses habis', stacks, 'Klik nama proses untuk melihat dokumennya.'),
            {'type': 'bars', 'title': 'Penyebab terlambat', 'items': [{'label': label, 'value': causes[c], 'display': f'{causes[c]} pekerjaan', 'tone': WAIT_TONES.get(c, 'violet')} for c, label in CAUSES if causes.get(c)], 'empty': 'Tidak ada proses yang terlambat pada periode ini.'},
            {'type': 'table', 'title': 'Rincian proses', 'columns': ['Proses', 'Selesai', 'Pelaksana terlambat', 'Proses terlambat', 'Dibuka lagi', 'Dikerjakan ulang', 'Ditolak', 'Median'], 'rows': table, 'empty': 'Belum ada pekerjaan selesai pada periode ini.',
             'hint': 'Proses terlambat = total waktunya melewati target, walau pelaksananya tepat waktu.'}]}

    # ------------------------------------------------------------------ persetujuan, tren, bukti
    def _aging(self, instances):
        groups = [('Di bawah 4 jam', 0, 4, 'mint'), ('4 sampai 8 jam', 4, 8, 'blue'), ('1 sampai 3 hari kerja', 8, 24, 'amber'), ('Lebih dari 3 hari kerja', 24, 10 ** 6, 'rose')]
        items = []
        for label, low, high, tone in groups:
            found = instances.filtered(lambda i, a=low, b=high: a * 3600 <= i.active_seconds < b * 3600)
            items.append({'label': label, 'value': len(found), 'display': str(len(found)), 'tone': tone, 'action': self._records(f'Persetujuan: {label}', [('id', 'in', found.ids)]) if found else None})
        return {'type': 'bars', 'title': 'Umur persetujuan yang menunggu', 'items': items if instances else [], 'empty': 'Tidak ada persetujuan yang menunggu.', 'hint': 'Dalam jam kerja.'}

    def _page_approvals(self, period, params):
        """Setiap orang melihat antreannya sendiri; atasan dan Direktur melihat cakupannya."""
        wide = self._is_org() or self.env.user.has_group(TEAM)
        users = self.env.user | (self._employees().user_id if wide else self.env['res.users'])
        pending = self._open([('process_code', '=', 'approval'), ('credited_user_id', 'in', users.ids)]).sorted(lambda i: -i.active_seconds)
        rows = self.env['clickerp.approval.snapshot'].sudo().search([('period_id', '=', period.id), ('user_id', 'in', users.ids)]).sorted(lambda r: r.user_id.name)
        stages = defaultdict(lambda: [0, 0, 0])
        for instance in pending:
            line = self.env['clickerp.approval.approver'].sudo().browse(instance.res_id).exists() if instance.res_model == 'clickerp.approval.approver' else None
            stage = stages[line.request_id.category_id.name if line else instance.process_id.name]
            stage[0] += 1
            stage[1] += instance.active_seconds
            stage[2] += instance.breached
        delegated = self.env['clickerp.sla.instance'].search([('company_id', '=', self.env.company.id), ('process_code', '=', 'approval'), ('delegated', '=', True), ('credited_user_id', 'in', users.ids)], limit=20)
        table = {'type': 'table', 'title': 'Menunggu keputusan', 'columns': ['Permintaan', 'Penyetuju', 'Menunggu', 'Terpakai'], 'empty': 'Tidak ada persetujuan yang menunggu.',
                 'rows': [[self._cell(i.res_name or '-', action=self._to_sla(i)), i.credited_user_id.sudo().name, duration(i.active_seconds), self._cell(f'{i.progress_percent}%', 'rose' if i.breached else 'mint', bar=min(i.progress_percent, 100))] for i in pending[:40]]}
        sections = [{'type': 'cards', 'items': [
            {'label': 'Menunggu', 'icon': 'stamp', 'display': str(len(pending)), 'tone': 'amber' if pending else 'mint'},
            {'label': 'Lewat target', 'icon': 'clock', 'display': str(len(pending.filtered('breached'))), 'tone': 'rose' if pending.filtered('breached') else 'mint'},
            {'label': 'Dieskalasi', 'icon': 'bell', 'display': str(len(pending.filtered('escalated_at'))), 'tone': 'coral' if pending.filtered('escalated_at') else 'mint'},
            {'label': 'Didelegasikan', 'icon': 'repeat', 'display': str(len(delegated)), 'tone': 'blue'}]}, {**self._aging(pending), 'half': True},
            {'type': 'bars', 'title': 'Tertahan per jenis persetujuan', 'half': True, 'items': [{'label': k, 'value': n, 'display': f'{n} menunggu, rata-rata {duration(s / n)}', 'tone': 'rose' if b else 'amber'} for k, (n, s, b) in sorted(stages.items(), key=lambda x: -x[1][1])], 'empty': 'Tidak ada yang tertahan.'},
            table, {'type': 'table', 'title': 'Kecepatan memutuskan', 'hint': 'Setiap penyetuju punya jamnya sendiri, termasuk saat persetujuan diminta bersamaan.', 'columns': ['Penyetuju', 'Diputuskan', 'Menunggu', 'Lewat target', 'Median', 'P90'], 'empty': 'Belum ada keputusan pada periode ini.',
                    'rows': [[r.user_id.name, str(r.decided_count), str(r.pending_count), str(r.late_count), duration(r.median_seconds) if r.has_percentiles else 'Sampel kurang', duration(r.p90_seconds) if r.has_percentiles else 'Sampel kurang'] for r in rows]},
            {'type': 'table', 'title': 'Persetujuan yang didelegasikan', 'columns': ['Permintaan', 'Penyetuju asal', 'Pengganti', 'Keadaan'], 'empty': 'Belum ada delegasi.',
             'rows': [[self._cell(i.res_name or '-', action=self._to_sla(i)), i.owner_id.sudo().name or '-', i.credited_user_id.sudo().name or '-', dict(PHASES)[i.phase]] for i in delegated]}]
        return {'title': 'Persetujuan', 'subtitle': '' if wide else 'Antrean Anda', 'sections': sections}

    def _page_trends(self, period, params):
        self._require_org()
        history = self._history([('scope', '=', 'company')])
        rows = [[s.period_id.name, str(s.sample), *[self._score_cell(s, n) for n in ('speed', 'throughput', 'quality', 'composite')], dict(s._fields['status'].selection)[s.status], str(s.revision)] for s in history]
        departments = self.env['clickerp.kpi.snapshot'].sudo()._latest([('period_id', '=', period.id), ('scope', '=', 'department')]).filtered('sample').department_id
        return {'title': 'Tren dan Riwayat', 'subtitle': 'Periode terkunci tidak berubah. Koreksi resmi muncul sebagai revisi.', 'sections': [
            self._trend('Seluruh perusahaan', history), *[self._trend(d.name, self._history([('scope', '=', 'department'), ('department_id', '=', d.id)])) for d in departments.sorted('name')[:8]],
            {'type': 'table', 'title': 'Laporan periode', 'columns': ['Periode', 'Pekerjaan', 'Kecepatan', 'Produktivitas', 'Kualitas', 'Gabungan', 'Status', 'Revisi'], 'rows': rows, 'empty': 'Belum ada periode dengan hasil.'}]}

    def _page_sla(self, period, params):
        instance = self.env['clickerp.sla.instance'].browse(int(params.get('instance_id') or 0)).exists()
        if not instance:
            raise UserError(self.env._('Pekerjaan ini tidak ditemukan.'))
        instance.check_access('read')
        i = instance.sudo()
        now = self.env['clickerp.work.hours']._now()
        begin, finish = i.started_at, i.done_at or now
        for row in i.interval_ids:
            begin, finish = min(begin, row.started_at), max(finish, row.ended_at or now)
        span = max((finish - begin).total_seconds(), 1)
        lanes = defaultdict(list)
        for row in i.interval_ids:
            stop = row.ended_at or finish
            label = (row.user_id.name or 'Belum ada pelaksana') if row.kind == 'hold' else dict(PHASES)[row.kind]
            lanes[(row.kind != 'hold', label, WAIT_TONES['active' if row.kind == 'hold' else row.kind])].append(
                {'left': round(100 * (row.started_at - begin).total_seconds() / span, 2), 'width': max(round(100 * (stop - row.started_at).total_seconds() / span, 2), .6),
                 'title': f'{label}: {self._local(row.started_at)} sampai {self._local(row.ended_at) or "sekarang"}, {duration(row.active_seconds if row.kind == "hold" else row.business_seconds)} jam kerja'})
        events = [{'at': self._local(e.occurred_at), 'label': dict(EVENTS)[e.kind], 'detail': self._stage(i, e.detail), 'actor': e.actor_id.name or 'Sistem',
                   'tone': {'complete': 'mint', 'breach': 'rose', 'escalate': 'rose', 'warning': 'amber', 'reject': 'rose', 'rework': 'amber', 'reopen': 'amber', 'pause': 'blue', 'approval_handoff': 'amber'}.get(e.kind, 'violet')} for e in i.event_ids.sorted(lambda e: (e.occurred_at, e.id))]
        people = [('Penanggung jawab', i.owner_id.name), ('Pelaksana', i.credited_user_id.name), ('Penyetuju', i.approver_id.name), ('Kontributor', ', '.join(i.contributor_ids.mapped('name'))), ('Pembantu', ', '.join(i.assistant_ids.mapped('name')))]
        facts = [*[(k, v) for k, v in people if v], ('Proses', i.process_id.name), ('Kebijakan', i.policy_version_id.display_name), ('Kalender', i.calendar_id.name), ('Kerumitan', f'{i.complexity_id.name or "Biasa"} (bobot {number(i.weight, 1)})'),
                 ('Bukti penyelesaian', dict(i._fields['validation'].selection)[i.validation]), ('Penyebab terlambat', dict(CAUSES).get(i.delay_cause) or '-'), ('Siklus', str(i.cycle)), ('Dibuka lagi', str(i.reopen_count))]
        if i.adjusted_seconds:
            facts.append(('Koreksi resmi', duration(i.adjusted_seconds)))
        sections = [{'type': 'cards', 'items': [
            {'label': 'Keadaan', 'icon': 'activity', 'display': dict(PHASES)[i.phase], 'tone': WAIT_TONES.get(i.phase, 'mint' if i.phase == 'done' else 'neutral'), 'note': self._stage(i, i.stage)},
            {'label': 'Waktu aktif', 'icon': 'clock', 'display': duration(i.active_seconds), 'tone': 'rose' if i.breached else 'mint', 'note': f'Target {duration(i.target_seconds)}', 'percent': min(i.progress_percent, 100)},
            {'label': 'Menunggu pihak luar', 'icon': 'hourglass', 'display': duration(i.external_seconds), 'tone': 'blue'}, {'label': 'Menunggu persetujuan', 'icon': 'stamp', 'display': duration(i.approval_seconds), 'tone': 'amber'}]},
            {'type': 'timeline', 'title': 'Garis waktu', 'hint': f'{self._local(begin)} sampai {self._local(finish)}', 'lanes': [{'label': k[1], 'tone': k[2], 'segments': v} for k, v in sorted(lanes.items(), key=lambda x: x[0])], 'events': events},
            {'type': 'facts', 'title': 'Rincian', 'items': [{'label': k, 'value': v} for k, v in facts]}]
        chain = self.env['clickerp.sla.instance'].search([('correlation_id', '=', i.correlation_id), ('id', '!=', i.id)], order='started_at', limit=30) | self.env['clickerp.sla.instance'].search([('parent_id', '=', i.id)])
        if chain:
            sections.append(self._work_table('Rangkaian dokumen yang sama', chain, '', who=True))
        return {'title': i.res_name or 'Pekerjaan', 'subtitle': i.process_id.name, 'sections': sections, 'buttons': [
            {'label': 'Buka dokumen', 'method': 'action_open_document', 'id': i.id}, *([{'label': 'Alihkan / Delegasikan', 'method': 'action_reassign', 'id': i.id}] if instance.can_manage else []), {'label': 'Ajukan klarifikasi', 'method': 'action_clarify', 'id': i.id}]}
