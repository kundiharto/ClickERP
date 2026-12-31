{
    'name': 'ClickERP — Shop Floor',
    'summary': 'Layar kios operator lantai produksi: work order, timer, instruksi kerja bertahap, pencatatan hasil, hambatan',
    'description': 'Setara fitur Shop Floor (Odoo Enterprise) yang dibangun dari nol di atas Manufaktur Community.',
    'version': '20.0.0.4.1',
    'category': 'Manufacturing/Manufacturing',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['mrp', 'hr', 'maintenance', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'wizard/copy_steps_views.xml',
        'views/step_views.xml',
        'views/shopfloor_views.xml',
        'views/maintenance_views.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_mrp_shopfloor/static/src/**/*'],
    },
    'application': False,
    'installable': True,
}
