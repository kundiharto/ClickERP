{
    'name': 'ClickERP — Pinjaman Demo',
    'summary': 'Unit demo jelas dipinjam siapa, sejak kapan, dan kapan kembali; bisa langsung dilanjutkan menjadi penjualan',
    'description': 'Memakai perpindahan stok yang ada. Unit yang dipinjam tetap milik perusahaan dan tidak terhitung siap jual.',
    'version': '20.0.0.1.0',
    'category': 'Sales/Sales',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['sale_stock', 'clickerp_quotation', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'data/loan_data.xml',
        'report/receipt.xml',
        'views/loan_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
