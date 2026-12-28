{
    'name': 'ClickERP — Pencocokan Tagihan Vendor',
    'summary': 'Pencocokan 3 arah: tagihan vendor dibandingkan dengan order pembelian dan barang yang diterima; tandai atau tahan pembayarannya, dan potong uang mukanya. Penerimaan yang melebihi pesanan ditanyakan sebelum masuk stok',
    'version': '20.0.0.4.1',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['purchase_stock', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'views/account_move_views.xml',
        'views/res_config_settings_views.xml',
        'views/over_receipt_views.xml',
        'report/purchase_order.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
