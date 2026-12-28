{
    'name': 'ClickERP — Pasokan Pesanan',
    'summary': 'Status tiap barang di pesanan, permintaan pembelian dari kebutuhan pesanan, dan alokasi yang aman saat PO dibatalkan',
    'description': 'Memakai kaitan stok bawaan antara penerimaan dan pengiriman, tanpa catatan stok kedua. '
                   'Sales melihat status dan tanggalnya saja; pemasok, nomor PO, dan harga beli tidak ikut.',
    'version': '20.0.0.1.0',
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
    ],
    'installable': True,
    'auto_install': True,
}
