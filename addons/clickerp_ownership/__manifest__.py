{
    'name': 'ClickERP — Riwayat Penanggung Jawab',
    'summary': 'Riwayat pergantian PJ, pencatat pertama, dan sumber lead yang tidak dapat diubah; koreksi hanya oleh Manajer Penjualan dengan alasan',
    'description': 'Berlaku untuk prospek, kontak, dan penawaran. Setiap perubahan tercatat sendiri. Nilai lama selalu tetap terlihat.',
    'version': '20.0.0.1.0',
    'category': 'Sales/CRM',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['crm', 'sale_management', 'sale_crm', 'clickerp_guide', 'clickerp_brand'],
    'data': [
        'security/ir.access.csv',
        'views/ownership_views.xml',
        'data/guide.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
}
