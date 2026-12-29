{
    'name': 'ClickERP — Anti-Duplikat Kontak 4 Lapis + Lookup Maps',
    'summary': 'Normalisasi, blokir keras/peringatan lunak, Duplicate Radar, Duplicate Hygiene & Safe Merge untuk kontak; adapter opsional Google Places (BYOK) / OSM Photon',
    'description': 'Lapis 1 normalisasi (nama, telepon E.164, email, NPWP/NIK, alamat). Lapis 2 layanan dedupe (HARD BLOCK hanya NPWP/NIK/ID tempat, '
                   'sisanya peringatan lunak dengan skor pg_trgm). Lapis 3 Duplicate Radar (Owl) di form kontak/lead. Lapis 4 Duplicate Hygiene '
                   '(kandidat harian) + Safe Merge non-destruktif (arsip, alias, jejak). Adapter lookup perusahaan online bawaan MATI (provider none).',
    'version': '20.0.0.5.0',
    'category': 'Contacts',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['base', 'mail', 'contacts', 'crm', 'base_import', 'clickerp_guide', 'clickerp_smartfill'],
    'data': [
        'security/dedupe_security.xml',
        'security/ir.access.csv',
        'data/dedupe_data.xml',
        'views/res_partner_views.xml',
        'views/candidate_views.xml',
        'views/merge_wizard_views.xml',
        'views/settings_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'clickerp_partner_dedupe/static/src/radar/*.js',
            'clickerp_partner_dedupe/static/src/radar/*.xml',
            'clickerp_partner_dedupe/static/src/radar/*.scss',
            'clickerp_partner_dedupe/static/src/import/*.js',
        ],
        'web.assets_unit_tests': ['clickerp_partner_dedupe/static/tests/**/*.test.js'],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
