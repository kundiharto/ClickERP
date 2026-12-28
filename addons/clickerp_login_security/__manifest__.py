{
    'name': 'ClickERP — Keamanan Masuk',
    'summary': 'Kata sandi, kode masuk per peran, dan kunci layar dalam satu halaman pengaturan',
    'description': 'Memakai kode masuk, batas waktu, dan aturan kata sandi bawaan. Bawaannya mati sampai administrator memilihnya. '
                   'Peran yang wajib memakai kode masuk tidak terkunci bila kodenya belum disiapkan: aplikasi menuntun menyiapkannya saat masuk.',
    'version': '20.0.0.1.0',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['auth_password_policy', 'auth_timeout', 'auth_totp_mail', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'views/policy_views.xml',
        'views/user_views.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_login_security/static/src/**/*'],
    },
    'post_init_hook': '_keep_current_rules',
    'uninstall_hook': '_remove_choices',
    'installable': True,
}
