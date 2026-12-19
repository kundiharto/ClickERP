{
    'name': 'ClickERP — Pendapatan dan Beban Ditangguhkan',
    'summary': 'Tanggal penangguhan per baris faktur/tagihan, entri bulanan otomatis atau manual berkelompok, laporan Pendapatan Diterima di Muka dan Beban Dibayar di Muka',
    'version': '20.0.0.1.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_account_reports'],
    'data': [
        'data/cron.xml',
        'data/reports.xml',
        'views/settings_views.xml',
        'views/move_views.xml',
    ],
    'installable': True,
}
