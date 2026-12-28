{
    'name': 'ClickERP — Hak Akhir Karyawan',
    'summary': 'Pesangon, penghargaan masa kerja, penggantian hak, dan uang kompensasi kontrak dari Keluar Kerja, disetujui orang kedua lalu menjadi tagihan',
    'description': 'Tabel masa kerja, pengali tiap alasan, dan lapisan pajaknya bertanggal berlaku dan bisa diubah. Bawaannya PP 35/2021. '
                   'Pajaknya dihitung terpisah dari gaji, dan hitungan yang sudah disetujui tidak ikut berubah.',
    'version': '20.0.0.1.0',
    'category': 'Human Resources/Employees',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_hcm_payroll', 'clickerp_payroll_policy', 'clickerp_approvals', 'account'],
    'data': [
        'security/ir.access.csv',
        'data/rule_pp35.xml',
        'data/approval.xml',
        'report/severance_report.xml',
        'views/severance_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
