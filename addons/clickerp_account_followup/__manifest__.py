{
    'name': 'ClickERP — Tindak Lanjut Piutang',
    'summary': 'Pengingat faktur jatuh tempo bertingkat: email, aktivitas, proses massal, penjadwalan otomatis, laporan',
    'version': '20.0.0.3.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'mail', 'clickerp_account_reports'],
    'data': [
        'security/ir.access.csv',
        'data/mail_template.xml',
        'data/cron.xml',
        'data/report.xml',
        'views/followup_views.xml',
        'views/hold_views.xml',
    ],
    'installable': True,
}
