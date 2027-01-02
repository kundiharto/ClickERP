{
    'name': 'ClickERP — Migrasi Pintar',
    'summary': 'Memandu perpindahan dari sistem lama: pengguna, pelanggan, vendor, produk, stok, dan riwayat transaksinya, dengan Meja Konfirmasi untuk data yang meragukan',
    'description': 'Sistem lama hanya dibaca. Setiap data mengingat asalnya, jadi mengulang migrasi memperbarui dan tidak menggandakan. '
                   'Yang meragukan tidak ditebak: menjadi pertanyaan untuk orang yang paling tahu. Isian yang sudah diubah orang di ClickERP tidak ditimpa.',
    'version': '20.0.0.5.0',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_setup', 'clickerp_vault', 'clickerp_partner_dedupe', 'clickerp_ownership', 'clickerp_roles', 'clickerp_sale_control', 'clickerp_serial', 'clickerp_pi_measure', 'clickerp_product_dedupe', 'clickerp_barcode', 'clickerp_pi_inquiry', 'clickerp_warranty', 'clickerp_pi_creative', 'clickerp_order_supply', 'contacts'],
    'data': ['security/ir.access.csv', 'data/cron.xml', 'data/guide.xml', 'views/migration_views.xml', 'views/old_docs_views.xml'],
    'assets': {
        'web.assets_backend': ['clickerp_migration/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_migration/static/tests/**/*.test.js'],
    },
    'post_init_hook': '_open_first',
    'installable': True,
    'application': False,
    'auto_install': ['clickerp_setup'],
}
