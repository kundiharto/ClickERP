{
    'name': 'ClickERP — Digitalisasi Faktur dengan AI',
    'summary': 'Baca faktur/tagihan vendor (PDF atau gambar) dengan Claude vision: isi otomatis mitra, tanggal, baris; posting otomatis per vendor',
    'version': '20.0.0.2.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_ai', 'clickerp_smartfill'],
    'data': ['data/cron.xml', 'views/digitize_views.xml'],
    'installable': True,
}
