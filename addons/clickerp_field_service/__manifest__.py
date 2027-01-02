{
    'name': 'ClickERP — Layanan Lapangan (Field Service)',
    'summary': 'Tugas lapangan di atas Project: jadwal, pekerja, timer, material, lembar kerja, tanda tangan pelanggan, faktur, navigasi, integrasi Planning dan Helpdesk',
    'description': 'Setara aplikasi Field Service Odoo 20 (Enterprise), dibangun dari nol di atas project, sale, Planning, dan Helpdesk ClickERP. '
                   'Catatan: halaman dokumentasi Field Service tidak dapat dibaca saat riset; fitur mengikuti ringkasan dokumentasi Planning dan pengetahuan umum.',
    'version': '20.0.0.4.3',
    'category': 'Services/Field Service',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_address', 'project', 'project_account', 'sale', 'stock', 'clickerp_planning', 'clickerp_helpdesk'],
    'data': [
        'security/ir.access.csv',
        'data/fsm_data.xml',
        'report/report.xml',
        'wizard/plan_task_views.xml',
        'views/task_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_field_service/static/src/**/*'],
    },
    'installable': True,
    'application': True,
}
