{
    'name': 'ClickERP — Kalibrasi Alat Standar',
    'summary': 'Alat standar milik sendiri diingatkan sebelum jadwal kalibrasinya, dan pemeriksaan mutu memperingatkan bila alatnya lewat jadwal',
    'description': 'Jadwalnya dibaca dari permintaan perawatan preventif yang masih terbuka. Batas harinya diatur Manajer Mutu per kategori alat.',
    'version': '20.0.0.1.0',
    'category': 'Manufacturing/Quality',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['maintenance', 'clickerp_quality', 'clickerp_insights', 'clickerp_project', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'views/equipment_views.xml',
        'views/quality_views.xml',
        'data/guide.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'auto_install': True,
}
