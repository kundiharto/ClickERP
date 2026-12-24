{
    'name': 'ClickERP — Product Intelligence: Mesin Harga',
    'summary': 'Harga Lantai, Rekomendasi, dan Daftar per baris Inquiry; dihitung otomatis dari biaya nyata, termin, kurs, aturan, dan riwayat penjualan',
    'description': 'Perhitungan pasti tanpa AI: HPP aktif beserta umur dan kursnya, biaya modal termin, aturan penyesuaian berbatas, dan kalibrasi '
                   'riwayat menang/kalah. Harga manual tidak pernah ditimpa; harga di bawah batas memerlukan persetujuan Penyetuju Diskon sebelum '
                   'menjadi penawaran. Biaya dan margin hanya terlihat oleh yang berhak.',
    'version': '20.0.0.2.0',
    'category': 'Sales/Product Intelligence',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_pi_inquiry', 'clickerp_pi_sourcing', 'clickerp_approvals', 'clickerp_smartfill', 'clickerp_guide', 'clickerp_ai',
                'stock_account'],
    'data': [
        'security/pricing_security.xml',
        'security/ir.access.csv',
        'data/pricing_data.xml',
        'views/config_views.xml',
        'views/override_views.xml',
        'views/inquiry_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_pi_pricing/static/src/**/*'],
    },
    'installable': True,
    'application': False,
}
