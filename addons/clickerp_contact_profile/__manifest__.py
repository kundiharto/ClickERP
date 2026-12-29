{
    'name': 'ClickERP — Profil Kontak',
    'summary': 'Hubungan antarperusahaan, industri tambahan, peran orang di perusahaan pelanggan, dan tautan media sosial',
    'description': 'Peran bisa dipakai untuk mengusulkan penerima penawaran, faktur, dan pemberitahuan pengiriman; bawaannya mati. '
                   'Hubungan hanya informasi: tidak memindahkan penanggung jawab, perlindungan, atau piutang.',
    'version': '20.0.0.1.0',
    'category': 'Sales/CRM',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['contacts', 'clickerp_partner_dedupe', 'clickerp_pi_measure', 'clickerp_market_project', 'clickerp_quotation', 'clickerp_wa_hub', 'clickerp_ai', 'stock', 'account'],
    'data': [
        'security/ir.access.csv',
        'data/profile_data.xml',
        'views/config_views.xml',
        'views/partner_views.xml',
    ],
    'installable': True,
}
