{
    'name': 'ClickERP — Smart Fill (Zero-Friction Data Entry)',
    'summary': 'Fondasi isian cepat: SmartFillService, Preset, zona tempel/seret (paste/drop) dan penanda keyakinan rendah',
    'description': 'Standar Zero-Friction Data Entry (docs/STANDAR_ZERO_FRICTION.md): hierarki derived → preset → lookup → parse → manual; '
                   'keluaran seragam {value, source, confidence}; komponen PasteOrDropZone; sorotan isian berkeyakinan rendah; '
                   'alat audit "field wajib saat draft". Berjalan penuh tanpa kunci AI; AI hanya fallback opsional lewat clickerp_ai.',
    'version': '20.0.0.1.0',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'mail', 'clickerp_guide'],
    'data': [
        'security/smartfill_security.xml',
        'security/ir.access.csv',
        'views/preset_views.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_smartfill/static/src/**/*'],
    },
    'installable': True,
    'application': False,
}
