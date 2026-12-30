{
    'name': 'ClickERP — PLM (Perubahan Teknik)',
    'summary': 'Engineering Change Order: revisi BoM berversi, tahap & persetujuan, perbandingan perubahan, penerapan terjadwal',
    'description': 'Setara aplikasi PLM Odoo Enterprise (bagian ECO & revisi BoM), dibangun dari nol di atas mrp.bom Community.',
    'version': '20.0.0.4.1',
    'category': 'Manufacturing/PLM',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['mrp', 'mail', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'data/plm_data.xml',
        'views/plm_views.xml',
        'views/impact_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
