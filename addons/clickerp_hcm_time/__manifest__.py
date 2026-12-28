{
    'name': 'ClickERP — Waktu Kerja',
    'summary': 'Impor mesin absen, koreksi absensi, area absen, libur nasional, hak cuti tahunan, dan pengganti saat cuti',
    'description': 'Melengkapi Absensi dan Cuti yang sudah ada: data mesin absen masuk lewat berkas CSV yang diperiksa baris demi baris, karyawan mengajukan koreksi '
                   'yang diputuskan atasannya, dan persetujuan berpindah ke pengganti selama penyetujunya cuti. Semua aturannya diatur di Kebijakan SDM.',
    'version': '20.0.0.2.0',
    'category': 'Human Resources',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_hcm', 'clickerp_payroll_policy', 'clickerp_approvals', 'clickerp_planning', 'hr_holidays_attendance'],
    'data': [
        'security/ir.access.csv',
        'data/cron.xml',
        'views/policy_views.xml',
        'views/import_views.xml',
        'views/correction_views.xml',
        'views/issue_views.xml',
        'views/attendance_views.xml',
        'views/leave_views.xml',
        'views/kiosk_views.xml',
        'wizard/holiday_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {
        'hr_attendance.assets_public_attendance': ['clickerp_hcm_time/static/src/kiosk/*'],
    },
    'installable': True,
}
