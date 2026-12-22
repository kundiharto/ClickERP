{
    'name': 'ClickERP — Product Intelligence: Dossier & Product 360°',
    'summary': 'Spesifikasi terstruktur per kategori, relasi produk, aplikasi/FAQ, skor kelengkapan dossier, dan tampilan Product 360° baca-saja',
    'description': 'Fase 4 Product Intelligence: definisi atribut spesifikasi sebagai data (parameter ukur, rentang, akurasi, resolusi, satuan, '
                   'kondisi operasi), spesifikasi per produk yang dapat diverifikasi, relasi produk (aksesori, kompatibel, suku cadang, konsumabel, '
                   'alternatif, pelengkap) tanpa siklus, aplikasi dan FAQ sebagai sumber pengetahuan, dokumen produk berjenis dengan masa berlaku, '
                   'skor kelengkapan dossier, revisi spesifikasi yang menandai penawaran terbuka, dan Product 360° sebagai layanan agregasi baca-saja.',
    'version': '20.0.0.1.0',
    'category': 'Sales/Product Intelligence',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_pi_core', 'clickerp_documents', 'clickerp_smartfill'],
    'data': [
        'security/ir.access.csv',
        'data/dossier_data.xml',
        'views/spec_views.xml',
        'views/relation_views.xml',
        'views/knowledge_views.xml',
        'views/impact_views.xml',
        'views/product_views.xml',
        'wizard/wizard_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {'web.assets_backend': ['clickerp_pi_dossier/static/src/**/*']},
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
