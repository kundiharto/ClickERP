{
    'name': 'ClickERP — Kartu Garansi',
    'summary': 'Garansi tiap barang terkirim tercatat di Alat Pelanggan, bisa diperpanjang, diingatkan sebelum habis, dan ikut berpindah ke unit pengganti',
    'description': 'Garansi yang tanggalnya diketik sendiri diputuskan Manajer Layanan sebelum perbaikannya gratis.',
    'version': '20.0.0.1.0',
    'category': 'Services/Helpdesk',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_customer_calibration', 'clickerp_helpdesk_repair', 'clickerp_return_claim'],
    'data': [
        'security/ir.access.csv',
        'views/unit_views.xml',
        'views/policy_views.xml',
        'views/link_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
    'auto_install': True,
}
