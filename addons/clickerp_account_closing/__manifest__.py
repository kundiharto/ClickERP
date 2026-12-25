{
    'name': 'ClickERP — Penutupan Tahunan',
    'summary': 'Daftar periksa penutupan tahun buku, entri penutup laba/rugi, dan penguncian periode',
    'version': '20.0.0.2.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account'],
    'data': ['security/ir.access.csv', 'views/closing_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
