{
    'name': 'ClickERP — Perbaikan dari Tiket',
    'summary': 'Agen Layanan meminta perbaikan alat dari tiket, dan Gudang meminta penawarannya ke Penjualan; isinya sudah terisi',
    'description': 'Agen tidak perlu hak Gudang. Status garansi mengikuti pengiriman asal, dan hanya Manajer Layanan yang dapat mengubahnya dengan alasan. '
                   'Gudang tidak perlu hak Penjualan: drafnya masuk ke sales pelanggan, dan harganya diisi Penjualan.',
    'version': '20.0.0.2.0',
    'category': 'Services/Helpdesk',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_helpdesk_stock', 'repair'],
    'data': [
        'security/ir.access.csv',
        'data/activity.xml',
        'wizard/request_views.xml',
        'views/repair_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
    'auto_install': True,
}
