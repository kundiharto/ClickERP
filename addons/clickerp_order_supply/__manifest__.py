{
    'name': 'ClickERP — Pasokan Pesanan',
    'summary': 'Status tiap barang di pesanan, pembelian dari kebutuhan pesanan, dan packing list yang memuat beberapa PO',
    'description': 'Memakai kaitan stok bawaan antara penerimaan dan pengiriman, tanpa catatan stok kedua. '
                   'Sales melihat status dan tanggalnya saja; pemasok, nomor PO, dan harga beli tidak ikut.',
    'version': '20.0.0.2.0',
    'category': 'Sales/Sales',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_roles'],
    'data': [
        'security/ir.access.csv',
        'views/sale_views.xml',
        'views/need_views.xml',
        'views/purchase_views.xml',
        'views/settings_views.xml',
        'views/packing_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
    'auto_install': True,
}
