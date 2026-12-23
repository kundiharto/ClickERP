{
    'name': 'ClickERP — Merek',
    'summary': 'Mengganti seluruh nama dan tautan merek Odoo pada antarmuka menjadi ClickERP',
    'version': '20.0.0.2.0',
    'category': 'Hidden',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'mail', 'portal', 'digest', 'clickerp_guide'],
    'data': [
        'views/webclient_templates.xml',
        'views/footer_templates.xml',
        'data/brand_data.xml',
        'data/bot_data.xml',
        'data/logo_data.xml',
    ],
    'installable': True,
}
