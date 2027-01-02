{
    'name': 'ClickERP — Pajak Indonesia',
    'summary': 'PPN masa & rekap, PPh 21/22/23/4(2) otomatis pada tagihan vendor, bukti potong, kompensasi PPN, laporan pajak',
    'description': 'Menambah di atas l10n_id dan l10n_id_efaktur_coretax: master objek pajak PPh, pemotongan otomatis pada tagihan vendor, '
                   'bukti potong, rekap Masa PPN (keluaran/masukan, kredit pajak masukan, kompensasi lebih bayar, jurnal penutup) dan laporan. '
                   'PENTING: tarif, kode objek, dan aturan adalah data awal berdasarkan riset per 20 Des 2026 dan HARUS diverifikasi terhadap '
                   'regulasi yang berlaku (lihat docs/pajak-indonesia.md).',
    'version': '20.0.0.9.2',
    'category': 'Accounting/Localizations',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['account', 'l10n_id', 'l10n_id_efaktur_coretax', 'clickerp_smartfill'],
    'data': [
        'security/security.xml',
        'security/ir.access.csv',
        'data/sequence.xml',
        'data/tax_objects.xml',
        'views/tax_views.xml',
        'views/inherit_views.xml',
        'views/fp_change_views.xml',
        'views/menus.xml',
        'views/number_import_views.xml',
        'views/withheld_views.xml',
        'report/reports.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
