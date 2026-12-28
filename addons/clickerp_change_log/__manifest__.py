{
    'name': 'ClickERP — Log Perubahan',
    'summary': 'Siapa mengubah atau menghapus data penting, kapan, dan nilai sebelumnya, dalam satu catatan yang hanya bertambah',
    'description': 'Mencatat harga, rekening, hak akses, pengaturan, dan penghapusan dokumen. Database menolak perubahan atas catatannya, '
                   'dan setiap beberapa menit catatan baru disegel berantai lalu disalin ke berkas di luar database.',
    'version': '20.0.0.1.0',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'clickerp_guide'],
    'data': [
        'security/security.xml',
        'security/ir.access.csv',
        'data/cron.xml',
        'views/log_views.xml',
        'views/rule_views.xml',
        'data/rules.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
