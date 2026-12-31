{
    'name': 'ClickERP — Pelacakan Nomor Seri',
    'summary': 'Pilih kapan nomor seri diminta dan untuk barang apa; stok lama diberi nomor saat dikirim',
    'description': 'Memakai nomor seri, telusur, dan nilai persediaan bawaan mesin stok. Bawaannya mati sampai Manajer Gudang memulainya.',
    'version': '20.0.0.1.1',
    'category': 'Supply Chain/Inventory',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_barcode_quality', 'clickerp_guide', 'sale_stock', 'repair'],
    'data': [
        'security/ir.access.csv',
        'views/policy_views.xml',
        'views/product_views.xml',
        'views/entry_views.xml',
        'views/picking_views.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_serial/static/src/**/*'],
    },
    'installable': True,
    'auto_install': True,
}
