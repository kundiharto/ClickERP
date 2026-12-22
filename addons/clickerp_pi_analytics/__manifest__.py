{
    'name': 'ClickERP — Product Intelligence: Analitik',
    'summary': 'Katalog metrik berdefinisi, dasbor Permintaan/Sourcing/Komersial/Konten/Kehadiran, prakiraan permintaan, anomali harga dan margin, alat AI baca-saja',
    'description': 'Fase 7 Product Intelligence: setiap metrik menampilkan definisi, rumus, sumber, dan pemiliknya; metrik tanpa sumber data tampil '
                   '"tidak tersedia" (bukan angka karangan); saran selalu menyebut alasan dan sumber; angka biaya dan margin hanya untuk yang berhak; '
                   'alat AI hanya membaca dan tidak dapat mengubah validitas maupun persetujuan.',
    'version': '20.0.0.1.0',
    'category': 'Sales/Product Intelligence',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_pi_core', 'clickerp_pi_inquiry', 'clickerp_pi_sourcing', 'clickerp_pi_dossier', 'clickerp_pi_creative',
                'clickerp_pi_content', 'clickerp_ai_native', 'clickerp_insights', 'clickerp_guide'],
    'data': [
        'security/ir.access.csv',
        'data/pi.metric.csv',
        'views/metric_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {'web.assets_backend': ['clickerp_pi_analytics/static/src/**/*']},
    'installable': True,
    'application': False,
}
