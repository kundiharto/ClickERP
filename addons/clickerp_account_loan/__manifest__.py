{
    'name': 'ClickERP — Pinjaman',
    'summary': 'Pencatatan pinjaman: jadwal angsuran (anuitas / pokok tetap), entri otomatis, penutupan, analisis pinjaman',
    'version': '20.0.0.2.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_smartfill', 'clickerp_bank_reconcile'],
    'data': ['security/ir.access.csv', 'views/loan_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
