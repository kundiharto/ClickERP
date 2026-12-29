{
    'name': 'ClickERP — Product Intelligence: Konten & Kehadiran Digital',
    'summary': 'Konten berversi dengan tinjauan dan pemeriksaan ulang saat terbit, registri website, URL produk dan publikasi, pemeriksa tautan, serta Peta Kehadiran',
    'description': 'Fase 6 Product Intelligence: konten (produk, edukasi, teknis, SEO, media sosial) berversi yang tak dapat diubah setelah disetujui, ide dari '
                   'pengetahuan produk, kalender dan antrean publikasi, registri website, pemetaan produk×website, pencatatan URL secara manual, pemeriksa '
                   'tautan terjadwal yang aman dari SSRF (hanya domain terdaftar, alamat privat ditolak), penandaan konten "Perlu Diperbarui" saat '
                   'spesifikasi, penawaran, atau aset sumber berubah, Product 360° tab Digital, dan Peta Kehadiran Digital.',
    'version': '20.0.0.5.0',
    'category': 'Marketing/Product Intelligence',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_pi_core', 'clickerp_pi_dossier', 'clickerp_pi_creative', 'clickerp_knowledge'],
    'data': [
        'security/pi_content_security.xml',
        'security/ir.access.csv',
        'data/content_data.xml',
        'views/website_views.xml',
        'views/content_views.xml',
        'views/publication_views.xml',
        'views/product_views.xml',
        'views/url_history_views.xml',
        'wizard/wizard_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_pi_content/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_pi_content/static/tests/**/*.test.js'],
    },
    'installable': True,
    'application': False,
}
