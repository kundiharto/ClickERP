{
    'name': 'ClickERP — Kirim Langsung dari Pemasok',
    'summary': 'Barang dikirim pemasok langsung ke pelanggan; posisinya terbaca di pesanan, dan bukti terimanya dicatat Pembelian',
    'description': 'Memakai rute kirim langsung bawaan. Barangnya tidak pernah masuk stok gudang, tetapi garansi dan nomor serinya tetap tercatat.',
    'version': '20.0.0.1.0',
    'category': 'Sales/Sales',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['stock_dropshipping', 'clickerp_order_supply', 'clickerp_order_confirm', 'clickerp_payment_stage', 'clickerp_serial'],
    'data': [
        'security/ir.access.csv',
        'views/views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
