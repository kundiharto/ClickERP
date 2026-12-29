{
    'name': 'ClickERP — Pencadangan',
    'summary': 'Database dan lampiran dicadangkan tiap malam, diperiksa, dan diuji pemulihannya; administrator diperingatkan bila terlewat',
    'description': 'Aplikasi mengatur jadwal, berapa lama cadangan disimpan, dan menampilkan hasilnya. Pekerjaannya dilakukan layanan "cadangan" di docker-compose.yml '
                   '(tools/cadangkan.sh), supaya cadangan tetap bisa dibuat dan dipulihkan walau aplikasinya bermasalah.',
    'version': '20.0.0.2.0',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_insights'],
    'data': [
        'security/ir.access.csv',
        'data/backup_data.xml',
        'views/backup_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
}
