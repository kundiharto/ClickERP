{
    'name': 'ClickERP — PI: Jembatan Inquiry ↔ Studio Kreatif',
    'summary': 'Buat permintaan kreatif langsung dari Inquiry: produk, pelanggan, kebutuhan, tenggat, dan lampiran ikut terbawa',
    'description': 'Modul jembatan (terpasang otomatis bila Inquiry dan Studio Kreatif sama-sama ada) supaya kedua modul tetap tidak saling bergantung. '
                   'Tombol "Permintaan Kreatif" di Inquiry membawa produk terpilih, nama pelanggan, uraian kebutuhan, prioritas, tenggat, dan lampiran '
                   'ke permintaan kreatif + brief tanpa ketik ulang; hubungan banyak-ke-banyak (satu inquiry banyak permintaan dan sebaliknya).',
    'version': '20.0.0.1.0',
    'category': 'Marketing/Product Intelligence',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_pi_inquiry', 'clickerp_pi_creative'],
    'data': ['views/inquiry_views.xml'],
    'auto_install': True,
    'installable': True,
    'application': False,
}
