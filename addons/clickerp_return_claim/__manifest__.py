{
    'name': 'ClickERP — Retur dan Klaim Pemasok',
    'summary': 'Satu kasus dari keluhan pelanggan sampai klaim ke pemasok: retur, nota kredit, dan jawaban klaim terhubung',
    'description': 'Panel Klaim di Peringatan Mutu menemukan dokumen asal, membuka draf sesuai hak pemakainya, dan mengingatkan klaim yang belum dijawab.',
    'version': '20.0.0.2.0',
    'category': 'Manufacturing/Quality',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_quality', 'clickerp_helpdesk_stock', 'purchase_stock', 'clickerp_insights'],
    'data': [
        'security/ir.access.csv',
        'views/alert_views.xml',
        'views/ticket_views.xml',
        'views/res_config_settings_views.xml',
        'data/guide.xml',
    ],
    'installable': True,
    'auto_install': True,
}
