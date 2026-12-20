{
    'name': 'ClickERP — Spreadsheet',
    'summary': 'Editor spreadsheet di Dokumen: data ClickERP (pivot/list), templat, bantuan AI, edit bersama waktu nyata',
    'description': 'Setara Documents Spreadsheet Odoo 20 (Enterprise). Memakai mesin spreadsheet LGPL bawaan Community; editor, penyisipan data, templat, AI, dan kolaborasi dibangun dari nol.',
    'version': '20.0.0.1.0',
    'category': 'Productivity/Documents',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_documents', 'spreadsheet', 'bus', 'clickerp_ai'],
    'data': [
        'security/ir.access.csv',
        'wizard/wizard_views.xml',
        'views/document_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'spreadsheet.o_spreadsheet': [
            'clickerp_spreadsheet/static/src/bundle/**/*.js',
            'clickerp_spreadsheet/static/src/bundle/**/*.xml',
        ],
        'web.assets_backend': [
            'clickerp_spreadsheet/static/src/assets/**/*.js',
            'clickerp_spreadsheet/static/src/**/*.scss',
        ],
    },
    'installable': True,
    'application': False,
}
