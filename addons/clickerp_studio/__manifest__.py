{
    'name': 'ClickERP — Workflow Studio',
    'summary': 'Laporan dan otomasi terjadwal, lewat formulir atau diminta ke AI; semua berjalan dengan hak pengguna dan disetujui manusia',
    'version': '20.0.0.1.0',
    'category': 'Productivity',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'mail', 'clickerp_ai'],
    'data': [
        'security/ir.access.csv',
        'data/cron.xml',
        'wizard/wizard_views.xml',
        'views/studio_views.xml',
        'views/field_views.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_studio/static/src/**/*'],
    },
    'application': True,
    'installable': True,
}
