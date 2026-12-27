{
    'name': 'ClickERP — Rekonsiliasi Bank',
    'summary': 'Layar Rekonsiliasi Bank: cocokkan transaksi bank dengan faktur/tagihan/pembayaran, model rekonsiliasi, selisih, mata uang asing, transfer gabungan, rekonsiliasi otomatis',
    'version': '20.0.0.4.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_bank_import'],
    'data': ['views/bank_rec_views.xml', 'views/res_config_settings_views.xml'],
    'assets': {
        'web.assets_backend': ['clickerp_bank_reconcile/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_bank_reconcile/static/tests/**/*.test.js'],
    },
    'installable': True,
}
