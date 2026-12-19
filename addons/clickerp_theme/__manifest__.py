{
    'name': 'ClickERP — Tema',
    'summary': 'Tema modern dan lapang: token warna, tipografi, bentuk, navbar terang',
    'version': '20.0.0.1.0',
    'category': 'Hidden',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'clickerp_brand'],
    'assets': {
        # Token harus didefinisikan sebelum variabel Odoo ber-!default
        'web._assets_primary_variables': [
            ('prepend', 'clickerp_theme/static/src/scss/primary_variables.scss'),
        ],
        'web.assets_backend': ['clickerp_theme/static/src/scss/clickerp.scss'],
        'web.assets_frontend': ['clickerp_theme/static/src/scss/clickerp.scss'],
    },
    'installable': True,
}
