{
    'name': 'ClickERP — Tautan Dokumen',
    'summary': 'Nomor dokumen di formulir dan daftar langsung membuka dokumennya, dan nomor dari luar terkunci sebagai teks',
    'description': 'Nomor asal, referensi, dan memo dicocokkan dengan dokumen di ClickERP saat ditampilkan. Tidak ada data yang diubah, '
                   'dan yang tidak boleh dibuka pembacanya tetap berupa teks.',
    'version': '20.0.0.1.0',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'account'],
    'data': [
        'views/account_views.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_doc_links/static/src/**/*'],
    },
    'installable': True,
    'auto_install': True,
}
