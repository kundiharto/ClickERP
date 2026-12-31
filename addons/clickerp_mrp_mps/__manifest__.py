{
    'name': 'ClickERP — Jadwal Induk Produksi (MPS)',
    'summary': 'Perencanaan pasokan per periode: peramalan, kebutuhan aktual & tidak langsung dari BoM, stok pengaman, usulan produksi/pembelian',
    'description': 'Setara Master Production Schedule Odoo Enterprise, dibangun dari nol. Replenish memakai aturan rute stok (manufaktur atau beli).',
    'version': '20.0.0.3.1',
    'category': 'Manufacturing/Manufacturing',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['mrp', 'clickerp_guide'],
    'data': ['security/ir.access.csv', 'data/sequence.xml', 'views/mps_views.xml'],
    'assets': {'web.assets_backend': ['clickerp_mrp_mps/static/src/**/*']},
    'installable': True,
}
