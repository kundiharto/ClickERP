{
    'name': 'ClickERP — Pembayaran Batch',
    'summary': 'Kelompokkan pembayaran masuk/keluar dalam satu batch, file bank (ISO 20022 / CSV), cetak daftar, rekonsiliasi sekaligus',
    'version': '20.0.0.2.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_bank_reconcile', 'clickerp_smartfill'],
    'data': [
        'security/ir.access.csv',
        'report/batch_report.xml',
        'views/batch_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
