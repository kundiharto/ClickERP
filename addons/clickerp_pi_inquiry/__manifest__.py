{
    'name': 'ClickERP — Product Intelligence: Inquiry',
    'summary': 'Permintaan produk (pelanggan atau internal), pencocokan beralasan, kelayakan per baris, dan Penawaran Cepat dari Lead',
    'description': 'Model Inquiry terpisah (DK-01) yang terhubung ke Lead CRM bila berasal dari pelanggan; pencocokan lokal (part number, alias, '
                   'kemiripan teks, spesifikasi) dengan AI sebagai usulan opsional; Penawaran Cepat hanya dari baris yang layak; '
                   'analitik permintaan tak terpenuhi.',
    'version': '20.0.0.9.0',
    'category': 'Sales/Product Intelligence',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_address', 'clickerp_pi_core', 'crm', 'sale_crm', 'hr', 'clickerp_partner_dedupe', 'clickerp_documents', 'clickerp_smartfill'],
    'data': [
        'security/ir.access.csv',
        'data/inquiry_data.xml',
        'data/synonym_data.xml',
        'views/inquiry_views.xml',
        'wizard/quick_quote_views.xml',
        'wizard/forecast_suggest_views.xml',
        'wizard/close_deal_views.xml',
        'views/crm_views.xml',
        'views/search_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'installable': True,
    'application': False,
}
