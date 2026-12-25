{
    'name': 'ClickERP — Product Intelligence: Master Pengukuran & Mesin Satuan',
    'summary': 'Parameter ukur, satuan teknis dengan konversi aman, kategori instrumen, industri, material, dan standar yang siap pakai',
    'description': 'Fase P0 katalog instrumen teknis: mesin satuan yang terpisah dari UoM transaksi (faktor, titik nol, rumus bernama, dan tabel '
                   'acuan; tanpa eval), kunci untuk konversi yang bergantung kondisi, impor tabel kekerasan dari salinan berlisensi, master lengkap '
                   'yang diisi sekali jalan dan idempoten, Usulkan Kategori dengan pemeriksaan kemiripan, Master Merek, serta verifikasi data dua orang yang luwes.',
    'version': '20.0.0.3.0',
    'category': 'Sales/Product Intelligence',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_pi_core', 'clickerp_documents', 'clickerp_smartfill', 'clickerp_guide'],
    'data': [
        'security/security.xml',
        'security/ir.access.csv',
        'views/master_views.xml',
        'views/unit_views.xml',
        'views/category_views.xml',
        'views/brand_views.xml',
        'wizard/wizard_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'post_init_hook': '_post_init',
    'installable': True,
    'application': False,
}
