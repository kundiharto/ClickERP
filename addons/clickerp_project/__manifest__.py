{
    'name': 'ClickERP — Proyek & Tugas',
    'summary': 'Tugas yang menyatu dengan dokumen bisnis, dan satu halaman untuk semua pekerjaan Anda',
    'description': 'Tugas dibuat langsung dari dokumen (pesanan, tiket, faktur, dan lainnya) dan selalu bisa kembali ke dokumen itu. '
                   'Pesanan yang perlu dipasang menjadi proyek dari templatnya dengan satu tombol. '
                   'Halaman Pekerjaan Saya terisi sendiri dari dokumen, tugas, aktivitas, dan persetujuan. Arsitektur: docs/kelola-kerja/README.md.',
    'version': '20.0.0.3.0',
    'category': 'Services/Project',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['project', 'sale', 'mail', 'clickerp_guide', 'clickerp_theme', 'clickerp_dashboard', 'clickerp_approvals', 'clickerp_pi_core'],
    'data': [
        'security/planning_groups.xml',
        'security/ir.access.csv',
        'data/project_data.xml',
        'data/install_template.xml',
        'views/task_views.xml',
        'views/task_create_views.xml',
        'views/planning_views.xml',
        'views/install_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {'web.assets_backend': ['clickerp_project/static/src/**/*']},
    'installable': True,
    'application': True,
}
