{
    'name': 'ClickERP — Laporan Keuangan',
    'summary': 'Neraca, Laba Rugi, Neraca Saldo, Buku Besar, Buku Besar Mitra, Umur Piutang/Hutang, Ringkasan Eksekutif',
    'description': 'Mesin evaluasi + tampilan untuk model account.report bawaan Community: perbandingan periode, drill-down ke jurnal, ekspor XLSX.',
    'version': '20.0.0.1.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_ai'],
    'data': [
        'data/reports.xml',
        'data/menus.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_account_reports/static/src/**/*'],
    },
    'installable': True,
}
