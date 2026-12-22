{
    'name': 'ClickERP — Tema',
    'summary': 'Design system ClickERP: token warna terang dan gelap, tipografi Inter, ikon Lucide, bentuk, navbar',
    'version': '20.0.0.2.0',
    'category': 'Hidden',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'clickerp_brand'],
    'assets': {
        # Token harus didefinisikan sebelum variabel Odoo ber-!default
        'web._assets_primary_variables': [
            ('prepend', 'clickerp_theme/static/src/scss/primary_variables.scss'),
        ],
        'web.assets_backend': [
            'clickerp_theme/static/src/scss/fonts.scss',
            'clickerp_theme/static/src/scss/tokens.scss',
            'clickerp_theme/static/src/scss/clickerp.scss',
            'clickerp_theme/static/src/icons/*',
            'clickerp_theme/static/src/theme/*',
        ],
        'web.assets_frontend': [
            'clickerp_theme/static/src/scss/fonts.scss',
            'clickerp_theme/static/src/scss/clickerp.scss',
        ],
        # Tema gelap: variabel di paling depan (menang atas !default), token di paling belakang
        'web.assets_web_dark': [
            ('prepend', 'clickerp_theme/static/src/scss/primary_variables_dark.scss'),
            'clickerp_theme/static/src/scss/tokens_dark.scss',
        ],
        'web.assets_backend_lazy_dark': [
            ('prepend', 'clickerp_theme/static/src/scss/primary_variables_dark.scss'),
        ],
    },
    'installable': True,
}
