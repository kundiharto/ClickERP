{
    'name': 'ClickERP — Pusat Panduan & Studi Kasus',
    'summary': 'Studi kasus per peran dari rutin sampai ekstrem, bantuan "?" di setiap layar, dan daftar peluang penyederhanaan untuk manajer',
    'description': 'Isi panduan ditulis di docs/tutorials dan dikemas ke folder content/ oleh tools/tutorials_tool.py; modul ini hanya membacanya. '
                   'Pencarian, penyaringan menurut hak, dan pencocokan layar berjalan tanpa AI. Dokumentasi: docs/tutorials/README.md.',
    'version': '20.0.0.1.2',
    'category': 'Productivity',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'mail', 'clickerp_theme', 'clickerp_guide', 'clickerp_dashboard'],
    'data': [
        'security/groups.xml',
        'security/ir.access.csv',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_help/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_help/static/tests/**/*.test.js'],
    },
    'installable': True,
    'application': True,
}
