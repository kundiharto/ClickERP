{
    'name': 'ClickERP — Langganan (Subscriptions)',
    'summary': 'Langganan berulang di atas pesanan penjualan: plan, penagihan otomatis, perpanjangan, upsell, penutupan/churn, laporan MRR/ARR',
    'description': 'Setara aplikasi Subscriptions Odoo 20 (Enterprise), dibangun dari nol di atas sale dan account Community. '
                   'Catatan: pembayaran otomatis lewat token kartu (payment provider) belum didukung; kegagalan pembayaran ditandai manual.',
    'version': '20.0.0.3.1',
    'category': 'Sales/Subscriptions',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['sale', 'account', 'mail', 'portal', 'clickerp_brand'],
    'data': [
        'security/subscription_security.xml',
        'security/ir.access.csv',
        'data/subscription_data.xml',
        'views/order_views.xml',
        'views/billing_wizard_views.xml',
        'views/plan_views.xml',
        'views/report_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'installable': True,
    'application': True,
}
