{
    'name': 'ClickERP — Sewa Alat',
    'summary': 'Jadwal sewa per unit alat dari penawaran sampai alatnya kembali: bentrok ditolak, tanggal kembali diingatkan, dan deposit dicatat sebagai titipan',
    'description': 'Jadwalnya menempel di peralatan, bukan di stok gudang. Penagihannya memakai pesanan dan faktur biasa, '
                   'dan depositnya memakai akun titipan serta pengajuan pengembalian di Uang Masuk & Pengembalian.',
    'version': '20.0.0.1.0',
    'category': 'Sales/Sales',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['sale_management', 'stock', 'account', 'clickerp_calibration', 'clickerp_quotation', 'clickerp_money_control', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'data/rental_data.xml',
        'wizard/wizard_views.xml',
        'views/rental_views.xml',
        'views/equipment_views.xml',
        'views/rule_views.xml',
        'views/sale_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
}
