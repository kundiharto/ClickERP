{
    'name': 'ClickERP — Wawasan SDM',
    'summary': 'Survei karyawan tanpa nama, simulasi perubahan tim, dan lima hal terpenting tiap minggu',
    'description': 'Survei yang jawabannya tidak bisa ditelusuri ke orangnya dan hanya tampil bila penjawabnya cukup banyak, simulasi perubahan tim yang tidak menyentuh data asli, '
                   'serta lima hal SDM yang paling perlu diperhatikan tiap minggu lengkap dengan bukti dan penanggung jawabnya.',
    'version': '20.0.0.1.0',
    'category': 'Human Resources',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_hcm_growth', 'clickerp_hcm_recruit', 'clickerp_hcm_time'],
    'data': [
        'security/ir.access.csv',
        'data/cron.xml',
        'views/pulse_views.xml',
        'views/scenario_views.xml',
        'views/brief_views.xml',
        'views/policy_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {'web.assets_backend': ['clickerp_hcm_insight/static/src/**/*']},
    'installable': True,
}
