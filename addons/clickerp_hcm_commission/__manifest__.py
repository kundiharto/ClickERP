{
    'name': 'ClickERP — Komisi Penjualan',
    'summary': 'Komisi dari uang yang sudah diterima atau margin, bertingkat, bisa dibagi, ditarik kembali saat retur, diperiksa dua orang, lalu masuk slip gaji',
    'description': 'Menghitung komisi dari angka yang sama dengan Laporan Penjualan. Setiap komisi menunjuk satu faktur, menyimpan aturannya saat dihitung, '
                   'dan tidak pernah terbayar dua kali. Setelah periodenya dikunci, jumlahnya masuk ke slip gaji sebagai penyesuaian.',
    'version': '20.0.0.1.0',
    'category': 'Human Resources',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_hcm_payroll', 'clickerp_sales_marketing_report'],
    'data': [
        'security/ir.access.csv',
        'data/salary_rule.xml',
        'data/cron.xml',
        'views/plan_views.xml',
        'views/split_views.xml',
        'views/period_views.xml',
        'views/policy_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
