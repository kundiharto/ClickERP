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


# ---------------------------------------------------------------- pimpinan SDM. Yang datanya belum ada disebut belum ada, bukan nol.
FEW = 5         # nilai kinerja dan sejenisnya tidak dibagi untuk kelompok sekecil ini


def _line(name, value, model, domain, sub='', kind='int', **more):
    """Baris tanpa dokumen tunggal: membuka daftarnya."""
    return {'model': model, 'id': 0, 'name': name, 'value': value, 'change': None, 'sub': sub, 'kind': kind, 'image': None, 'action': act_list(name, model, domain), **more}


@widget('kpi_turnover', ['hcm.offboarding', 'hr.employee'], 'Karyawan Keluar', 'Karyawan yang proses keluarnya selesai pada rentang waktu yang dipilih, menurut hari terakhirnya.', icon='log-out', color='coral')
def kpi_turnover(env, ctx):
    domain = [('state', '=', 'done'), *companies(env)]
    points, _prev, total, prev = ctx.series('hcm.offboarding', domain, 'last_day')
    active = env['hr.employee'].search_count(companies(env))
    rate = f'{100 * total / (active + total):.1f}'.replace('.', ',') + '% dari karyawan' if active + total else 'belum ada karyawan'
    return {'value': total, 'kind': 'int', 'note': rate, 'change': change(total, prev), 'good': 'down', 'caption': 'keluar', 'points': points, 'action': act_list('Karyawan keluar', 'hcm.offboarding', [*domain, *ctx.current('hcm.offboarding', 'last_day')])}


@widget('kpi_people_cost', ['hr.payslip'], 'Biaya Karyawan', 'Gaji kotor ditambah iuran yang ditanggung perusahaan, dari slip yang sudah divalidasi, menurut awal periodenya.', icon='wallet', color='violet')
def kpi_people_cost(env, ctx):
    domain = [('state', 'in', ('validated', 'paid')), *companies(env)]
    if not env['hr.payslip'].search_count(domain, limit=1):
        return None
    return flow(ctx, 'hr.payslip', domain, 'date_from', 'employer_cost:sum', 'Biaya karyawan', good=None, views=('list', 'form'))


@widget('hr_brief', ['hcm.brief.item'], 'Lima Hal Minggu Ini', 'Hal SDM terpenting minggu ini, disusun dari kontrak, beban, absensi, keahlian, dan survei.', icon='list-todo')
def hr_brief(env, ctx):
    domain = [('week', '>=', fields.Date.to_string(ctx.today - timedelta(days=ctx.today.weekday()))), ('state', 'in', ('new', 'doing')), *companies(env)]
    label = dict(env['hcm.brief.item']._fields['priority']._description_selection(env))
    items = [_item(i, None, sub=i.owner_id.sudo().name or 'Belum ada penanggung jawabnya', badge=label[i.priority], badge_bad=i.priority == 'high') for i in env['hcm.brief.item'].search(domain, order='rank', limit=LIMIT)]
    return {'items': items, 'icon': 'list-todo', 'empty_text': 'Tidak ada yang perlu perhatian minggu ini.', 'action': act_list('Lima hal minggu ini', 'hcm.brief.item', domain)}


@widget('hr_load', ['hcm.workload.signal'], 'Beban Tertinggi', 'Karyawan dengan indeks beban kerja tertinggi pada hitungan mingguan terakhir.', icon='activity')
def hr_load(env, ctx):
    base = [('is_latest', '=', True), *companies(env)]
    if not env['hcm.workload.signal'].search_count([*base, ('overload_level', '!=', 'incomplete')], limit=1):
        return None
    domain = [*base, ('overload_level', 'in', ('watch', 'high', 'critical'))]
    label = dict(env['hcm.workload.signal']._fields['overload_level']._description_selection(env))
    items = [_item(s, None, sub=s.main_driver or '', badge=label[s.overload_level], badge_bad=s.overload_level != 'watch') for s in env['hcm.workload.signal'].search(domain, order='score desc', limit=LIMIT)]
    return {'items': items, 'icon': 'activity', 'empty_text': 'Tidak ada yang bebannya berlebih.', 'action': act_list('Beban kerja', 'hcm.workload.signal', domain)}


@widget('hr_skill_risk', ['hr.skill', 'hcm.training'], 'Keahlian yang Rawan', 'Keahlian penting yang dikuasai lebih sedikit orang daripada batasnya.', icon='triangle-alert')
def hr_skill_risk(env, ctx):
    critical = env['hr.skill'].search([('hcm_critical', '=', True)])
    if not critical:
        return None
    thin = critical.filtered(lambda s: s.hcm_risk != 'ok').sorted('hcm_holder_count')
    items = [_item(s, None, sub=s.hcm_holder_names or 'Belum ada yang menguasai', badge=f'{s.hcm_holder_count} dari {s.hcm_min_people}', badge_bad=s.hcm_holder_count <= 1) for s in thin[:LIMIT]]
    return {'items': items, 'icon': 'triangle-alert', 'empty_text': 'Semua keahlian penting dikuasai cukup banyak orang.', 'action': act_list('Keahlian yang rawan', 'hr.skill', [('id', 'in', thin.ids)])}


@widget('hr_pipeline', ['hr.applicant'], 'Pelamar per Tahap', 'Lamaran yang masih berjalan saat ini, menurut arti tahapnya.', icon='contact')
def hr_pipeline(env, ctx):
    if 'hcm_state' not in env['hr.applicant']._fields:
        return None
    base, items = [('company_id', 'in', [*env.companies.ids, False])], []
    counts = dict(env['hr.applicant']._read_group([*base, ('hcm_state', '!=', False)], ['hcm_state'], ['__count']))
    for key, label in env['hr.applicant']._fields['hcm_state']._description_selection(env):
        if key not in ('hired', 'rejected', 'withdrawn') and counts.get(key):
            items.append(_line(label, counts[key], 'hr.applicant', [*base, ('hcm_state', '=', key)]))
    return {'items': items, 'icon': 'contact', 'empty_text': 'Tidak ada lamaran yang berjalan.', 'action': act_list('Lamaran', 'hr.applicant', base)}


@widget('hr_scores', ['hr.appraisal', 'hcm.review.line'], 'Sebaran Nilai Kinerja', 'Nilai akhir penilaian yang selesai dalam setahun terakhir. Hanya tampil bila sedikitnya lima orang.', icon='chart-column')
def hr_scores(env, ctx):
    since = fields.Date.to_string(ctx.today - timedelta(days=365))
    base = [('state', '=', 'done'), ('hcm_status', '=', 'complete'), ('hcm_to', '>=', since), *companies(env)]
    if len(env['hr.appraisal'].search(base).employee_id) < FEW:
        return None
    bands = [('80 ke atas', [('hcm_final', '>=', 80)]), ('60 sampai 79', [('hcm_final', '>=', 60), ('hcm_final', '<', 80)]), ('Di bawah 60', [('hcm_final', '<', 60)])]
    items = [_line(name, env['hr.appraisal'].search_count([*base, *part]), 'hr.appraisal', [*base, *part]) for name, part in bands]
    return {'items': items, 'icon': 'chart-column', 'empty_text': 'Belum ada penilaian yang selesai.', 'action': act_list('Penilaian selesai', 'hr.appraisal', base)}


@widget('hr_training', ['hcm.training', 'hcm.training.member'], 'Pelatihan', 'Pelatihan yang menunggu keputusan, sedang direncanakan, dan hasil pesertanya dalam setahun terakhir.', icon='book-open')
def hr_training(env, ctx):
    since = fields.Date.to_string(ctx.today - timedelta(days=365))
    if not env['hcm.training'].search_count(companies(env), limit=1):
        return None
    rows = [('Usulan menunggu keputusan', [('state', '=', 'suggested')]), ('Direncanakan', [('state', '=', 'planned')])]
    items = [_line(name, env['hcm.training'].search_count([*companies(env), *part]), 'hcm.training', [*companies(env), *part]) for name, part in rows]
    ended = [('training_id.state', '=', 'done'), ('training_id.date_end', '>=', since), *companies(env)]
    total = env['hcm.training.member'].search_count(ended)
    if total:
        passed = env['hcm.training.member'].search_count([*ended, ('state', '=', 'passed')])
        items.append(_line('Peserta yang lulus', passed, 'hcm.training', [*companies(env), ('state', '=', 'done')], sub=f'dari {total} peserta'))
    return {'items': items, 'icon': 'book-open', 'empty_text': 'Belum ada pelatihan.', 'action': act_list('Pelatihan', 'hcm.training', companies(env))}


@widget('hr_pulse', ['hcm.pulse', 'hcm.pulse.result'], 'Survei Terakhir', 'Bagian penjawab yang setuju pada survei terakhir yang hasilnya boleh ditampilkan.', icon='message-circle')
def hr_pulse(env, ctx):
    pulse = env['hcm.pulse'].search([('state', '=', 'closed'), ('result_state', '=', 'ready'), *companies(env)], order='closed_on desc, id desc', limit=1)
    if not pulse:
        return None
    rows = pulse.result_ids.filtered(lambda r: not r.group_name and r.status == 'available').sorted('favorable')
    items = [_item(r, None, name=r.question_id.name, sub=f'{r.count} penjawab', badge=f'{r.favorable:.0f}% setuju', badge_bad=r.favorable < 60, action=act_list(pulse.name, 'hcm.pulse', [('id', '=', pulse.id)])) for r in rows[:LIMIT]]
    return {'items': items, 'icon': 'message-circle', 'empty_text': 'Belum ada hasil.', 'action': act_list('Survei karyawan', 'hcm.pulse', [('id', '=', pulse.id)])}
