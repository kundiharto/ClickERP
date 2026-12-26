"""Kartu SDM. Kartu yang modulnya tidak terpasang tidak ikut tampil; angkanya memakai domain yang sama dengan daftar yang dibuka."""
from datetime import timedelta

from odoo import fields

from .period import change, tgl
from .registry import act_list, widget
from .widgets_kpi import companies, flow
from .widgets_list import LIMIT, _item, due_label

SOON = 60       # hari ke depan untuk kontrak dan masa percobaan


@widget('kpi_attendance_issues', ['hcm.attendance.issue'], 'Masalah Absensi', 'Absensi yang perlu dilihat saat ini: lupa absen keluar, hanya satu kali absen, absen saat cuti, dan sejenisnya.', icon='calendar-clock', color='coral')
def kpi_attendance_issues(env, ctx):
    domain = [('state', '=', 'open'), *companies(env)]
    points, _prev, total, prev = ctx.series('hcm.attendance.issue', companies(env), 'date')
    return {'value': env['hcm.attendance.issue'].search_count(domain), 'kind': 'int', 'change': change(total, prev), 'good': 'down', 'caption': 'masalah baru', 'points': points,
            'action': act_list('Masalah absensi', 'hcm.attendance.issue', domain)}


@widget('kpi_overtime', ['hr.overtime.request'], 'Jam Lembur Disetujui', 'Jumlah jam lembur yang disetujui atasan, menurut tanggal lemburnya.', icon='calendar-clock', color='amber')
def kpi_overtime(env, ctx):
    return flow(ctx, 'hr.overtime.request', [('state', '=', 'approved'), *companies(env)], 'date', 'hours:sum', 'Lembur disetujui', 'int', good='down', views=('list', 'form'))


@widget('hr_expiring', ['hr.employee', 'hcm.onboarding'], 'Kontrak dan Masa Percobaan', 'Kontrak dan masa percobaan yang berakhir dalam 60 hari, dari yang paling dekat.', icon='calendar-days')
def hr_expiring(env, ctx):
    first, last = fields.Date.to_string(ctx.today), fields.Date.to_string(ctx.today + timedelta(days=SOON))
    between = lambda name: ['&', (name, '>=', first), (name, '<=', last)]  # noqa: E731
    domain = [*companies(env), '|', *between('contract_date_end'), *between('trial_date_end')]
    found = []
    for employee in env['hr.employee'].search(domain):
        for day, label in ((employee.trial_date_end, 'Masa percobaan'), (employee.contract_date_end, 'Kontrak')):
            if day and ctx.today <= day <= ctx.today + timedelta(days=SOON):
                found.append((day, label, employee))
    items = [_item(e, None, sub=f'{label} sampai {tgl(day)}', badge=due_label(day, ctx.today), badge_bad=(day - ctx.today).days <= 14) for day, label, e in sorted(found, key=lambda f: (f[0], f[2].id))[:LIMIT]]
    return {'items': items, 'icon': 'calendar-days', 'empty_text': 'Tidak ada yang berakhir dalam 60 hari.', 'action': act_list('Kontrak dan masa percobaan', 'hr.employee', domain)}


@widget('hr_moves', ['hcm.onboarding', 'hcm.offboarding'], 'Masuk dan Keluar Kerja', 'Karyawan baru yang langkahnya belum selesai, dan karyawan yang sedang dalam proses keluar.', icon='user-plus')
def hr_moves(env, ctx):
    leaving, coming = [('state', 'in', ('draft', 'scheduled')), *companies(env)], [('state', '=', 'open'), *companies(env)]
    items = [_item(o, None, name=o.employee_id.name, sub='Hari terakhir belum diisi' if not o.last_day else f'Keluar {tgl(o.last_day)}', badge=due_label(o.last_day, ctx.today) if o.last_day else '',
                   badge_bad=bool(o.last_day and o.last_day < ctx.today)) for o in env['hcm.offboarding'].search(leaving, order='last_day', limit=LIMIT)]
    items += [_item(o, None, name=o.employee_id.name, sub=o.next_line or 'Semua langkah selesai', badge=f'{o.progress}%', badge_bad=o.late) for o in env['hcm.onboarding'].search(coming, order='date_due', limit=LIMIT)]
    return {'items': items[:LIMIT], 'icon': 'user-plus', 'empty_text': 'Tidak ada yang sedang masuk atau keluar.', 'action': act_list('Masuk kerja', 'hcm.onboarding', coming)}


@widget('hr_assets', ['hcm.asset.handover'], 'Barang yang Harus Kembali', 'Barang kantor yang sudah punya tanggal pengembalian dan belum diterima kembali.', icon='package-open')
def hr_assets(env, ctx):
    domain = [('state', '=', 'held'), ('date_due', '!=', False), *companies(env)]
    items = [_item(h, None, name=h.equipment_id.name, sub=h.employee_id.name, badge=due_label(h.date_due, ctx.today), badge_bad=h.date_due < ctx.today)
             for h in env['hcm.asset.handover'].search(domain, order='date_due', limit=LIMIT)]
    return {'items': items, 'icon': 'package-open', 'empty_text': 'Tidak ada barang yang ditunggu kembali.', 'action': act_list('Barang yang harus kembali', 'hcm.asset.handover', domain)}
