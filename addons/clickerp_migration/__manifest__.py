{
    'name': 'ClickERP — Migrasi Pintar',
    'summary': 'Memandu perpindahan dari sistem lama: pengguna, pelanggan, dan vendor, dengan Meja Konfirmasi untuk data yang meragukan',
    'description': 'Sistem lama hanya dibaca. Setiap data mengingat asalnya, jadi mengulang migrasi memperbarui dan tidak menggandakan. '
                   'Yang meragukan tidak ditebak: menjadi pertanyaan untuk orang yang paling tahu. Isian yang sudah diubah orang di ClickERP tidak ditimpa.',
    'version': '20.0.0.1.0',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_setup', 'clickerp_vault', 'clickerp_partner_dedupe', 'clickerp_ownership', 'clickerp_roles', 'contacts'],
    'data': ['security/ir.access.csv', 'data/cron.xml', 'views/migration_views.xml'],
    'assets': {
        'web.assets_backend': ['clickerp_migration/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_migration/static/tests/**/*.test.js'],
    },
    'post_init_hook': '_open_first',
    'installable': True,
    'application': False,
    'auto_install': ['clickerp_setup'],
}
