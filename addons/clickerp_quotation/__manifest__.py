{
    'name': 'ClickERP — Penawaran',
    'summary': 'Surat penawaran bermerek perusahaan dengan identitas dan templat pesan salesperson, nomor yang dapat diatur, dan hak memilih salesperson',
    'version': '20.0.0.2.0',
    'category': 'Sales/Sales',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['sale_management', 'sale_stock', 'sale_pdf_quote_builder', 'clickerp_guide', 'clickerp_brand', 'clickerp_pi_core', 'clickerp_wa_hub'],
    'data': [
        'security/quotation_security.xml',
        'security/ir.access.csv',
        'report/quotation_report.xml',
        'views/layout_views.xml',
        'views/template_views.xml',
        'views/profile_views.xml',
        'views/sale_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.report_assets_common': ['clickerp_quotation/static/src/scss/quotation_report.scss'],
    },
    'installable': True,
}
