{
    'name': 'ClickERP — Pasokan Pesanan',
    'summary': 'Status tiap barang di pesanan, pembelian dari kebutuhan pesanan, packing list yang memuat beberapa PO, rincian harga tiap pemasok beserta buktinya, dan Cek Harga',
    'description': 'Memakai kaitan stok bawaan antara penerimaan dan pengiriman, tanpa catatan stok kedua. '
                   'Sales melihat status dan tanggalnya saja; pemasok, nomor PO, dan harga beli tidak ikut.',
    'version': '20.0.0.6.0',
    'category': 'Sales/Sales',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_address', 'clickerp_roles'],
    'data': [
        'security/ir.access.csv',
        'views/sale_views.xml',
        'views/need_views.xml',
        'views/supplier_price_views.xml',
        'views/price_check_views.xml',
        'views/purchase_views.xml',
        'views/settings_views.xml',
        'views/packing_views.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_order_supply/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_order_supply/static/tests/**/*.test.js'],
    },
    'installable': True,
    'auto_install': True,
}
