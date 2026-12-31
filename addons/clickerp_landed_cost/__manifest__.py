{
    'name': 'ClickERP — Biaya Impor ke Nilai Stok',
    'summary': 'Ongkos kirim, bea masuk, dan biaya lokal dibagi ke nilai barang yang diterima, dengan isian awal dari Analisis Biaya',
    'version': '20.0.0.1.2',
    'category': 'Supply Chain/Inventory',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['stock_landed_costs', 'clickerp_pi_sourcing', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'data/cost_products.xml',
        'views/landed_cost_views.xml',
        'views/picking_views.xml',
        'views/res_config_settings_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
    'application': False,
}
