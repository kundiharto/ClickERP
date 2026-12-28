{
    'name': 'ClickERP — Prakiraan Arus Kas',
    'summary': 'Cukupkah uangnya sampai 13 minggu ke depan: piutang menurut kebiasaan bayar, utang, gaji, pajak, angsuran, dan pengeluaran rutin. Beserta jadwal pembayaran per tagihan',
    'description': 'Melengkapi mesin prakiraan lokal (tanpa AI) dan memberinya layar. Tanya AI dan Insights memakai angka yang sama. '
                   'Gaji, setoran, pajak, dan pinjaman ikut dihitung bila modulnya terpasang.',
    'version': '20.0.0.3.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'purchase', 'sale', 'clickerp_ai_native', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'views/cash_views.xml',
        'data/cron.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_cash_forecast/static/src/*'],
        'web.assets_unit_tests': ['clickerp_cash_forecast/static/tests/**/*.test.js'],
    },
    'installable': True,
}
