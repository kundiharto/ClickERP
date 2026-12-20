{
    'name': 'ClickERP — Anggaran Analitik',
    'summary': 'Anggaran per akun analitik: dianggarkan vs tercapai vs teoritis, revisi, hasilkan periode, laporan anggaran',
    'version': '20.0.0.1.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'analytic', 'clickerp_account_reports'],
    'data': [
        'security/ir.access.csv',
        'views/budget_views.xml',
        'data/report.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
