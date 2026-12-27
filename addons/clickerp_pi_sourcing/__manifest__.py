{
    'name': 'ClickERP — Product Intelligence: Sourcing, Verifikasi & Biaya',
    'summary': 'Profil pemasok, kutipan pemasok bermasa berlaku (sinkron ke harga beli), analisis biaya mendarat, discovery produk, dan verifikasi pemasok/komersial',
    'description': 'Fase 3 Product Intelligence: satu produk banyak pemasok dan kutipan berbeda masa berlaku; kutipan yang lolos verifikasi '
                   'menulis product.supplierinfo dan menutupnya saat ditarik/digantikan; analisis biaya mendarat (kurs tabel atau manual, '
                   'freight, bea, PPN impor, PPh 22 bertahap) yang menjadi dasar biaya versi penawaran; Discovery Request dari Inquiry; '
                   'perbandingan kandidat; kinerja pemasok dihitung dari penerimaan.',
    'version': '20.0.0.3.1',
    'category': 'Purchase/Product Intelligence',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_pi_core', 'purchase', 'purchase_stock', 'clickerp_partner_dedupe', 'clickerp_documents', 'clickerp_smartfill'],
    'data': [
        'security/ir.access.csv',
        'data/sourcing_data.xml',
        'views/supplier_views.xml',
        'views/quotation_views.xml',
        'views/cost_views.xml',
        'views/discovery_views.xml',
        'views/verification_views.xml',
        'views/settings_views.xml',
        'views/supplier_order_views.xml',
        'views/quote_cost_views.xml',
        'wizard/wizard_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'installable': True,
    'application': False,
}
