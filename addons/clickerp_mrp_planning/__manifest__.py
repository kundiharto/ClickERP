{
    'name': 'ClickERP — Penjadwalan Produksi (Gantt)',
    'summary': 'Jadwal work order per work center dalam tampilan Gantt: seret-lepas, deteksi bentrok, jadwal otomatis maju/mundur, utilisasi',
    'description': 'Setara menu Planning (Gantt) Odoo Enterprise, dibangun dari nol memakai mesin penjadwalan Community.',
    'version': '20.0.0.1.0',
    'category': 'Manufacturing/Manufacturing',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['mrp'],
    'data': ['views/planning_views.xml'],
    'assets': {'web.assets_backend': ['clickerp_mrp_planning/static/src/**/*']},
    'installable': True,
}
