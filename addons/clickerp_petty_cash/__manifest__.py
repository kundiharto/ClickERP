{
    'name': 'ClickERP — Kas Kecil',
    'summary': 'Laci kas: catat pengeluaran beserta bonnya, isi ulang, dan hitung laci tanpa menulis debit dan kredit',
    'description': 'Satu layar untuk laci kas: saldo berjalan, pengeluaran dengan foto bon, isi ulang dari bank, dan hitungan laci. Selisih di atas batas disetujui orang lain. '
                   'Membayar tagihan dengan jurnal kas langsung mengurangi saldonya.',
    'version': '20.0.0.1.0',
    'category': 'Accounting/Accounting',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'clickerp_smartfill', 'clickerp_bank_reconcile'],
    'data': [
        'security/ir.access.csv',
        'views/petty_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
