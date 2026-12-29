{
    'name': 'ClickERP — Mesin Alamat (Address Engine)',
    'summary': 'Master wilayah (provinsi→kelurahan, kode pos, alias), alamat terpadu multi-negara, snapshot dokumen, parser alamat, dan komponen AddressInput',
    'description': 'Satu sumber kebenaran alamat: model wilayah + AddressService (pencarian bertingkat/typo, reverse lookup kode pos, validasi, '
                   'format cetak, parser alamat Indonesia, deteksi duplikat) dan komponen Owl AddressInput. Seed lokal lewat perintah '
                   '`odoo-bin seed_addresses`. Tanpa API berbayar; semua data dapat dimuat offline.',
    'version': '20.0.0.2.1',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['base_address_extended', 'sale', 'purchase', 'stock', 'account', 'crm', 'hr', 'clickerp_brand', 'clickerp_smartfill', 'clickerp_ai'],
    'data': [
        'security/address_security.xml',
        'security/ir.access.csv',
        'data/country_data.xml',
        'data/alias_data.xml',
        'views/region_views.xml',
        'views/partner_address_views.xml',
        'views/host_views.xml',
        'views/hygiene_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'clickerp_address/static/src/**/*.js',
            'clickerp_address/static/src/**/*.xml',
            'clickerp_address/static/src/**/*.scss',
        ],
        'web.assets_unit_tests': ['clickerp_address/static/tests/**/*.test.js'],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
