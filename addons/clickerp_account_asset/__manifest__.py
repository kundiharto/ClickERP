{
    'name': 'ClickERP — Aset Tetap dan Penyusutan',
    'summary': 'Aset tetap/tidak lancar, model penyusutan (garis lurus, menurun, menurun lalu garis lurus), papan penyusutan, penjualan/pelepasan',
    'version': '20.0.0.2.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_smartfill'],
    'data': [
        'security/ir.access.csv',
        'data/cron.xml',
        'data/default_models.xml',
        'views/wizard_views.xml',
        'views/account_asset_views.xml',
        'views/account_account_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
