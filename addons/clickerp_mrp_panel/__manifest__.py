{
    'name': 'ClickERP — Panel Kontrol Manufaktur',
    'summary': 'Dasbor manufaktur: pesanan terlambat, kekurangan bahan, OEE, waktu henti, throughput, mutu, plus rekomendasi AI',
    'description': 'Pusat kendali produksi. Menambah aturan rekomendasi proaktif (clickerp_insights) khusus manufaktur.',
    'version': '20.0.0.1.0',
    'category': 'Manufacturing/Manufacturing',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['mrp', 'clickerp_insights', 'clickerp_ai', 'clickerp_mrp_shopfloor', 'clickerp_mrp_planning'],
    'data': ['views/panel_views.xml'],
    'assets': {'web.assets_backend': ['clickerp_mrp_panel/static/src/**/*']},
    'installable': True,
}
