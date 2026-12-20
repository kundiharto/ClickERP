{
    'name': 'ClickERP — Planning (Jadwal Shift)',
    'summary': 'Jadwal shift karyawan dan material: peran, templat, shift terbuka, tukar/lepas shift, pengulangan, penerbitan, rencana otomatis',
    'description': 'Setara aplikasi Planning Odoo 20 (Enterprise), dibangun dari nol di atas hr dan resource Community.',
    'version': '20.0.0.1.0',
    'category': 'Services/Planning',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['hr', 'resource', 'mail', 'clickerp_brand'],
    'data': [
        'security/planning_security.xml',
        'security/ir.access.csv',
        'data/planning_data.xml',
        'data/mail_templates.xml',
        'wizard/wizard_views.xml',
        'views/planning_views.xml',
        'views/config_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'clickerp_planning/static/src/*.js',
            'clickerp_planning/static/src/*.xml',
            'clickerp_planning/static/src/*.scss',
        ],
    },
    'installable': True,
    'application': True,
}
