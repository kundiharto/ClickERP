{
    'name': 'ClickERP — WhatsApp di Otomasi Pemasaran',
    'summary': 'Langkah “Kirim WhatsApp” di alur kampanye, dengan persetujuan promosi, batas harian, jeda antarpesan, dan saklar henti',
    'description': 'Jembatan antara Otomasi Pemasaran dan WhatsApp. Terpasang sendiri bila keduanya ada; masing-masing tetap berjalan tanpa modul ini. '
                   'Pesan melewati penentu izin, template, antrean, dan log yang sama dengan kirim manual.',
    'version': '20.0.0.1.0',
    'category': 'Marketing/WhatsApp',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_wa_hub', 'clickerp_marketing_automation'],
    'data': [
        'security/ir.access.csv',
        'data/template_data.xml',
        'views/campaign_views.xml',
        'views/hub_views.xml',
        'wizard/control_views.xml',
        'data/guide.xml',
    ],
    'auto_install': True,
    'installable': True,
}
