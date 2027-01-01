{
    'name': 'ClickERP — Kendali Keuangan',
    'summary': 'Persetujuan pembayaran keluar, jurnal manual, dan nota kredit, serta jejak audit, dalam satu halaman pengaturan',
    'description': 'Memakai Gerbang Persetujuan dan jejak audit bawaan. Semuanya mati sampai administrator memilihnya. '
                   'Yang sudah disetujui lewat jalurnya sendiri, misalnya pengembalian dana dan pembayaran batch, tidak diminta dua kali.',
    'version': '20.0.0.2.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_roles'],
    'data': [
        'security/ir.access.csv',
        'data/gates.xml',
        'views/control_views.xml',
        'views/payment_views.xml',
        'views/move_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
