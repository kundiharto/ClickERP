{
    'name': 'ClickERP — Laporan Keuangan',
    'summary': 'Neraca, Laba Rugi, Neraca Saldo, Buku Besar, Buku Besar Mitra, Umur Piutang/Hutang, Ringkasan Eksekutif, serta cetakan bukti jurnal dan bukti pembayaran',
    'description': 'Mesin evaluasi + tampilan untuk model account.report bawaan Community: perbandingan periode, drill-down ke jurnal, ekspor XLSX.',
    'version': '20.0.0.3.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_ai'],
    'data': [
        'data/reports.xml',
        'data/menus.xml',
        'report/journal_voucher.xml',
        'report/payment_receipt.xml',
        'views/res_config_settings_views.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_account_reports/static/src/**/*'],
    },
    'installable': True,
}
