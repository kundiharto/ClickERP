{
    'name': 'ClickERP — Tiket: Barang dan Garansi',
    'summary': 'Tiket menyimpan barang, nomor seri, pesanan, dan sisa garansi dari riwayat pengiriman pelanggan',
    'description': 'Agen Layanan melihat ringkasan pengiriman tanpa harga. Garansi dihitung dari tanggal kirim dan masa garansi di baris pesanan.',
    'version': '20.0.0.3.0',
    'category': 'Services/Helpdesk',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_helpdesk', 'clickerp_quotation'],
    'data': [
        'security/ir.access.csv',
        'wizard/delivered_views.xml',
        'views/ticket_views.xml',
        'views/settings_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
    'auto_install': True,
}
