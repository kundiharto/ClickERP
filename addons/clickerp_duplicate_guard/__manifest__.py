{
    'name': 'ClickERP — Cegah Data Ganda',
    'summary': 'Peringatan dengan tautan ke data yang sudah ada saat mengetik; penyimpanan hanya ditahan bila nomor resminya pasti sama',
    'description': 'Tagihan vendor, Faktur Pajak masukan, penawaran, lead, Inquiry, karyawan, rekening bank, dan aset. Simpanan yang terkirim dua kali karena koneksi '
                   'putus dan berkas impor yang sama tidak membuat data kembar.',
    'version': '20.0.0.5.0',
    'category': 'Productivity',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'base_import', 'account', 'sale', 'crm', 'hr', 'clickerp_smartfill', 'clickerp_partner_dedupe', 'clickerp_account_asset',
                'clickerp_pi_inquiry', 'clickerp_l10n_id_tax', 'purchase'],
    'data': [
        'security/ir.access.csv',
        'views/views.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_duplicate_guard/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_duplicate_guard/static/tests/**/*.test.js'],
    },
    'installable': True,
}
