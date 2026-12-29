{
    'name': 'ClickERP — Privasi Kontak',
    'summary': 'Nomor rekening dan NPWP mitra tersamar bagi yang tidak memerlukannya, dan siapa yang melihat lengkap bisa diatur',
    'description': 'Bawaannya peran Keuangan dan Pembelian melihat nomor lengkap, sedangkan pengguna lain hanya empat angka terakhirnya. '
                   'Berlaku di layar, ekspor, pencarian, pengelompokan, riwayat perubahan, dan asisten AI. Dokumen dan hitungan tetap memakai nomor aslinya.',
    'version': '20.0.0.1.0',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_vault', 'clickerp_partner_dedupe', 'clickerp_roles'],
    'data': [
        'security/ir.access.csv',
        'data/privacy_data.xml',
        'views/privacy_views.xml',
    ],
    'post_init_hook': '_mask_old_history',
    'installable': True,
}
