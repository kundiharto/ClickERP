{
    'name': 'ClickERP — Product Intelligence: Studio Komunikasi Pemasaran',
    'summary': 'Permintaan & brief kreatif, pustaka aset digital berversi, katalog/brosur dengan versi penawaran tersemat, persetujuan kreatif, foto produk dan galerinya, brosur berfoto, dan penandaan aset yang kedaluwarsa',
    'description': 'Fase 5 Product Intelligence: Creative Request (desain grafis, fotografi produk, video, brosur & katalog, copy, ilustrasi) dengan papan kanban '
                   'dan ketergantungan komersial otomatis (materi ber-harga tertahan sampai harga disetujui), brief terstruktur berversi dengan klaim, '
                   'Digital Asset Management sebagai perluasan Dokumen (satu aset banyak produk, hak guna opsional, status kreatif, versi), katalog/brosur '
                   'tersusun yang menyematkan versi penawaran, Creative Approval (pembuat ≠ penyetuju, putaran revisi terbatas lalu eskalasi), aset ber-harga '
                   'otomatis dipensiunkan saat versi penawaran berakhir, dan aset/katalog ditandai kedaluwarsa saat spesifikasi produk direvisi.',
    'version': '20.0.0.4.1',
    'category': 'Marketing/Product Intelligence',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_address', 'clickerp_pi_core', 'clickerp_pi_dossier', 'clickerp_documents', 'clickerp_marketing_automation', 'clickerp_sign', 'clickerp_ai'],
    'data': [
        'security/pi_creative_security.xml',
        'security/ir.access.csv',
        'data/creative_data.xml',
        'views/asset_type_views.xml',
        'views/request_views.xml',
        'views/brief_views.xml',
        'views/asset_views.xml',
        'views/catalog_views.xml',
        'views/product_views.xml',
        'views/integration_views.xml',
        'wizard/wizard_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {'web.assets_backend': ['clickerp_pi_creative/static/src/**/*']},
    'installable': True,
    'application': False,
}
