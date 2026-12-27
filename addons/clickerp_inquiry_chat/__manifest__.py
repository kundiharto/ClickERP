{
    'name': 'ClickERP — Inquiry dari WhatsApp',
    'summary': 'Pilih pesan pelanggan di WhatsApp, periksa, lalu jadikan Inquiry tanpa menyalin',
    'description': 'Pesan dibaca langsung dari OmniCRM dengan hak akun OmniCRM penggunanya. Hanya pesan yang dipilih yang tersimpan. Mati sejak awal; dinyalakan di Pengaturan.',
    'version': '20.0.0.1.0',
    'category': 'Sales/CRM',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_wa_hub', 'clickerp_pi_inquiry'],
    'data': [
        'security/chat_security.xml',
        'views/inquiry_views.xml',
        'views/res_config_settings_views.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_inquiry_chat/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_inquiry_chat/static/tests/**/*.test.js'],
    },
    'post_init_hook': 'post_init',
    'installable': True,
    'auto_install': True,
}
