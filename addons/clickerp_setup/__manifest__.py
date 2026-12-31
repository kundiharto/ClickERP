{
    'name': 'ClickERP — Pemandu Persiapan',
    'summary': 'Satu halaman yang memeriksa sendiri apa yang belum disiapkan sebelum ClickERP dipakai',
    'description': 'Statusnya dibaca dari data dan pengaturan yang ada, bukan dicentang orang. Tidak menyimpan pengaturan kedua kali: tombolnya membuka halaman aslinya. '
                   'Profil perusahaan mengisi pengaturannya sekaligus dari satu berkas: dibandingkan dulu, diterapkan per bagian, dan bisa dikembalikan. '
                   'Modul lain boleh mendaftarkan langkahnya sendiri lewat clickerp_setup.registry, dan bagian profilnya lewat clickerp_setup.profile.parts.',
    'version': '20.0.0.2.1',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_guide', 'clickerp_theme', 'clickerp_dashboard'],
    'data': ['security/ir.access.csv', 'views/setup_views.xml'],
    'assets': {
        'web.assets_backend': ['clickerp_setup/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_setup/static/tests/**/*.test.js'],
    },
    'installable': True,
    'application': False,
}
