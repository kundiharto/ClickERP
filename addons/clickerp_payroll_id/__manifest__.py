{
    'name': 'ClickERP — Payroll Indonesia',
    'summary': 'Lokalisasi payroll Indonesia: BPJS Kesehatan & Ketenagakerjaan, PPh 21 (TER & masa pajak terakhir), THR',
    'description': 'Struktur gaji, aturan, dan parameter Indonesia di atas clickerp_payroll. Semua tarif, batas, dan tabel '
                   'ada sebagai Parameter Aturan berversi tanggal sehingga bisa diperbarui tanpa mengubah kode. '
                   'PENTING: validasikan dengan konsultan pajak sebelum dipakai untuk penggajian sungguhan.',
    'version': '20.0.0.1.0',
    'category': 'Human Resources/Payroll',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_payroll', 'clickerp_smartfill'],
    'data': [
        'data/parameters.xml',
        'data/structure.xml',
        'views/hr_version_views.xml',
    ],
    'installable': True,
}
