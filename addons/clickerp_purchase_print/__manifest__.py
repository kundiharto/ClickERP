{
    'name': 'ClickERP — Format Order Pembelian',
    'summary': 'Surat order pembelian dan permintaan penawaran dengan format perusahaan, syarat pembelian, dan kolom tanda tangan',
    'description': 'Kepala dan kaki suratnya memakai Format Penawaran yang sudah ada, jadi identitas perusahaan cukup diatur sekali.',
    'version': '20.0.0.1.1',
    'category': 'Supply Chain/Purchase',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_address', 'purchase_stock', 'clickerp_quotation', 'clickerp_approvals', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'report/purchase_report.xml',
        'views/layout_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
