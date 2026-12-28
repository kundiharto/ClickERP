{
    'name': 'ClickERP — Pencocokan Tagihan Vendor',
    'summary': 'Pencocokan 3 arah: tagihan vendor dibandingkan dengan order pembelian dan barang yang diterima; tandai atau tahan pembayarannya, dan potong uang mukanya',
    'version': '20.0.0.3.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['purchase_stock', 'clickerp_guide'],
    'data': [
        'views/account_move_views.xml',
        'views/res_config_settings_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
