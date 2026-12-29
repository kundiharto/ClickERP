{
    'name': 'ClickERP — Performa dan Beban Sales',
    'summary': 'Indeks performa 30 dan 90 hari, poin beban, dan kapasitas tiap sales, dihitung dari dokumen yang sudah ada',
    'description': 'Menjadi dasar pembagian prospek. Omzet dan targetnya dibaca dari Laporan Penjualan, jam kerjanya dari Kinerja Kerja. Tidak dipakai untuk gaji dan komisi, dan tidak menugaskan apa pun.',
    'version': '20.0.0.1.0',
    'category': 'Sales/CRM',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_sales_marketing_report', 'clickerp_performance', 'clickerp_customer_protection', 'clickerp_market_project', 'clickerp_helpdesk_stock', 'clickerp_wa_hub', 'hr_attendance'],
    'data': [
        'security/ir.access.csv',
        'data/cron.xml',
        'views/policy_views.xml',
        'views/index_views.xml',
        'views/capacity_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
