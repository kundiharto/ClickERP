{
    'name': 'ClickERP — Cocokkan PO Pelanggan',
    'summary': 'PO pelanggan dibandingkan dengan penawaran yang mereka pegang: barang, jumlah, harga, dan total',
    'description': 'PO dibaca dari Excel, CSV, PDF, atau tempelan. Hasilnya tersimpan di riwayat. Penawaran hanya berubah bila orang memilih merevisinya dari PO, dan batas harganya tetap diperiksa.',
    'version': '20.0.0.2.0',
    'category': 'Sales/Sales',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_quotation', 'clickerp_smartfill'],
    'data': [
        'security/ir.access.csv',
        'views/po_match_views.xml',
        'views/sale_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
    'auto_install': True,
}
