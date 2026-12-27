{
    'name': 'ClickERP — Permintaan dari Situs',
    'summary': 'Formulir kontak di situs langsung menjadi peluang di CRM, lengkap dengan penanggung jawabnya',
    'version': '20.0.0.1.0',
    'category': 'Hidden',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_website', 'website_crm'],
    'data': [
        'views/res_config_settings_views.xml',
        'data/contact_form.xml',
    ],
    'installable': True,
    'auto_install': True,
    'uninstall_hook': 'uninstall_hook',
}
