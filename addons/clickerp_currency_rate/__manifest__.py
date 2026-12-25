{
    'name': 'ClickERP — Kurs Otomatis',
    'summary': 'Kurs harian Bank Indonesia atau Bank Sentral Eropa masuk sendiri ke tabel kurs, dengan riwayat dan peringatan bila gagal',
    'version': '20.0.0.2.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_guide', 'clickerp_insights'],
    'data': [
        'security/ir.access.csv',
        'data/cron.xml',
        'views/feed_views.xml',
        'data/guide.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
}
