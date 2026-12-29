{
    'name': 'ClickERP — Tema',
    'summary': 'Design system ClickERP: token warna terang dan gelap, tipografi Inter, ikon Lucide, bentuk, navbar',
    'version': '20.0.0.7.1',
    'category': 'Hidden',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'mail', 'clickerp_brand'],
    'data': [
        'views/discuss_channel_views.xml',
        'views/login_templates.xml',
    ],
    'assets': {
        # Token harus didefinisikan sebelum variabel Odoo ber-!default
        'web._assets_primary_variables': [
            ('prepend', 'clickerp_theme/static/src/scss/primary_variables.scss'),
        ],
        'web.assets_backend': [
            'clickerp_theme/static/src/scss/fonts.scss',
            'clickerp_theme/static/src/scss/tokens.scss',
            'clickerp_theme/static/src/scss/tokens_neu.scss',
            'clickerp_theme/static/src/scss/clickerp.scss',
            'clickerp_theme/static/src/icons/*',
            'clickerp_theme/static/src/theme/*',
            'clickerp_theme/static/src/chatter/*',
            'clickerp_theme/static/src/discuss/*',
        ],
        'web.assets_frontend': [
            'clickerp_theme/static/src/scss/fonts.scss',
            'clickerp_theme/static/src/scss/tokens.scss',
            'clickerp_theme/static/src/scss/tokens_dark_values.scss',
            'clickerp_theme/static/src/scss/clickerp.scss',
            'clickerp_theme/static/src/scss/login.scss',
        ],
        # Tema gelap: variabel di paling depan (menang atas !default), token di paling belakang
        'web.assets_web_dark': [
            ('prepend', 'clickerp_theme/static/src/scss/primary_variables_dark.scss'),
            'clickerp_theme/static/src/scss/tokens_dark_values.scss',
            'clickerp_theme/static/src/scss/tokens_dark.scss',
            'clickerp_theme/static/src/scss/tokens_neu_dark.scss',
        ],
        'web.assets_backend_lazy_dark': [
            ('prepend', 'clickerp_theme/static/src/scss/primary_variables_dark.scss'),
        ],
        'web.assets_unit_tests': ['clickerp_theme/static/tests/**/*.test.js'],
    },
    'installable': True,
}
