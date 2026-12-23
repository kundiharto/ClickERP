{
    'name': 'ClickERP — Situs Web',
    'summary': 'Menjaga tampilan ClickERP di halaman masuk saat modul Situs Web terpasang',
    'version': '20.0.0.1.0',
    'category': 'Hidden',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_theme', 'website'],
    'data': [
        'views/website_templates.xml',
    ],
    'installable': True,
    'auto_install': True,
    'uninstall_hook': 'uninstall_hook',
}
