{
    'name': 'ClickERP — Knowledge',
    'summary': 'Basis pengetahuan: artikel bersarang, hak akses per artikel, favorit, templat, riwayat versi, properti, berbagi web',
    'description': 'Setara aplikasi Knowledge Odoo 20 (Enterprise), dibangun dari nol di atas mail dan editor Html Community.',
    'version': '20.0.0.2.0',
    'category': 'Productivity/Knowledge',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['mail', 'portal', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'data/knowledge_data.xml',
        'views/article_views.xml',
        'views/settings_views.xml',
        'views/menus.xml',
    ],
    'installable': True,
    'application': True,
}
