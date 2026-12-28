{
    'name': 'ClickERP — Impor Mutasi Bank',
    'summary': 'Impor mutasi bank dari CAMT.053, CSV, XLSX, OFX, QIF; deteksi duplikat; riwayat berkas dan data asal dari bank',
    'version': '20.0.0.3.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_smartfill'],
    'data': [
        'security/ir.access.csv',
        'views/bank_import_views.xml',
    ],
    'installable': True,
}
