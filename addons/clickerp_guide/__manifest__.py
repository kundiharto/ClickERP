{
    'name': 'ClickERP — Panduan Pengguna',
    'summary': 'Panduan kontekstual di semua form: "Langkah Anda", penyorotan tombol/field berikutnya, bantuan layar kosong',
    'description': 'Aturan panduan berbasis data (per model, status, dan hak pengguna) yang ditampilkan sebagai banner di atas form, '
                   'menyorot tombol dan field yang perlu dikerjakan, serta mengisi bantuan layar kosong. Standar penulisan ada di docs/STANDAR_PANDUAN_PENGGUNA.md.',
    'version': '20.0.0.4.1',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'mail', 'base_setup'],
    'data': [
        'security/ir.access.csv',
        'views/rule_views.xml',
        'views/action_views.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_guide/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_guide/static/tests/**/*.test.js'],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
