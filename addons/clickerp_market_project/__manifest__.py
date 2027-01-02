{
    'name': 'ClickERP — Proyek Pasar',
    'summary': 'Proyek dan tender dicatat sebelum pembelinya diketahui, lengkap dengan paket, pihak terkait, bukti, dan penemunya',
    'description': 'Permintaan yang masuk dicocokkan dengan proyek yang sudah terdaftar. Hanya mengatur koordinasi dan pengakuan di dalam perusahaan, '
                   'bukan hak atas proyek atau pengadaan pemerintah.',
    'version': '20.0.0.2.1',
    'category': 'Sales/CRM',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_address', 'clickerp_ownership', 'clickerp_customer_protection', 'clickerp_pi_inquiry', 'clickerp_duplicate_guard'],
    'data': [
        'security/ir.access.csv',
        'data/project_data.xml',
        'wizard/wizard_views.xml',
        'views/project_views.xml',
        'views/link_views.xml',
        'views/rule_views.xml',
        'views/handover_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
