{
    'name': 'ClickERP — Baca Struk Pengeluaran',
    'summary': 'Foto struk menjadi draf pengeluaran: tanggal, total, kategori, dan tempat belanja terisi untuk diperiksa karyawan',
    'version': '20.0.0.1.0',
    'category': 'Human Resources/Expenses',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['hr_expense', 'clickerp_invoice_ai', 'clickerp_guide'],
    'data': [
        'data/cron.xml',
        'views/expense_views.xml',
        'views/settings_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
