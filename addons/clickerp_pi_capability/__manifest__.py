{
    'name': 'ClickERP — Product Intelligence: Kemampuan Ukur Produk',
    'summary': 'Satu alat dengan banyak parameter: rentang, akurasi, dan resolusi per seri dan per varian, dengan pencarian lintas satuan',
    'description': 'Fase P0 katalog instrumen teknis: kemampuan ukur, uji, dan analisis per produk; varian mewarisi, mengganti, atau meniadakan '
                   'kemampuan serinya; baris siap isi menurut kategori; tempel tabel dari datasheet; verifikasi dua orang yang luwes; '
                   'dan pencarian rentang yang menyamakan satuan tanpa mencampur basis.',
    'version': '20.0.0.1.0',
    'category': 'Sales/Product Intelligence',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_pi_measure', 'clickerp_pi_dossier'],
    'data': [
        'security/ir.access.csv',
        'views/capability_views.xml',
        'views/product_views.xml',
        'wizard/search_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
