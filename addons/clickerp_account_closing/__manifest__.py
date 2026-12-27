{
    'name': 'ClickERP — Penutupan Buku',
    'summary': 'Daftar periksa dan penguncian buku per tahun atau per bulan, serta entri penutup laba/rugi',
    'version': '20.0.0.4.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account'],
    'data': ['security/ir.access.csv', 'views/closing_views.xml', 'views/res_config_settings_views.xml', 'views/account_move_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
