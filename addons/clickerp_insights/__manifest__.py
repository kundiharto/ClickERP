{
    'name': 'ClickERP — Rekomendasi Proaktif',
    'summary': 'Sistem menyaring hal penting dan memberi rekomendasi tepat waktu: approval tertunda, invoice jatuh tempo, stok lambat, dan lainnya',
    'version': '20.0.0.1.0',
    'category': 'Productivity',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'clickerp_ai'],
    'data': [
        'security/ir.access.csv',
        'data/cron.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_insights/static/src/**/*'],
    },
    'installable': True,
}
