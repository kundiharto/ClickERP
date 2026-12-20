{
    'name': 'ClickERP — AI Inti',
    'summary': 'Kotak perintah AI: bertanya ke data, mengusulkan tindakan, dan mengeksekusi setelah disetujui',
    'description': 'Lapisan alat terhadap ORM dengan hak pengguna (tanpa sudo), persetujuan manusia untuk setiap perubahan, dan log audit.',
    'version': '20.0.0.1.0',
    'category': 'Productivity',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'mail', 'clickerp_brand'],
    'data': [
        'security/ir.access.csv',
        'views/ai_views.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_ai/static/src/**/*'],
    },
    'application': True,
    'installable': True,
}
