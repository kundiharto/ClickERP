{
    'name': 'ClickERP — Rekonsiliasi Bank',
    'summary': 'Layar Bank Matching: cocokkan transaksi bank dengan faktur/tagihan/pembayaran, model rekonsiliasi, selisih, rekonsiliasi otomatis',
    'version': '20.0.0.1.1',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_bank_import'],
    'data': ['views/bank_rec_views.xml'],
    'assets': {
        'web.assets_backend': ['clickerp_bank_reconcile/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_bank_reconcile/static/tests/**/*.test.js'],
    },
    'installable': True,
}
