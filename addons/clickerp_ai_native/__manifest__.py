{
    'name': 'ClickERP — AI-Native: Analitik, Prakiraan & Agen',
    'summary': 'Deteksi anomali yang belajar dari umpan balik, prakiraan arus kas/stok/penjualan, dan agen yang menjalankan paket tindakan dengan batas risiko',
    'description': 'Menghubungkan AI, Insight, dan persetujuan: alat analitik untuk asisten, rekomendasi proaktif dari statistik, '
                   'paket tindakan satu persetujuan, dan otonomi terbatas per kebijakan (nonaktif secara bawaan, selalu dengan hak pengguna layanan).',
    'version': '20.0.0.1.0',
    'category': 'Productivity',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_ai', 'clickerp_insights', 'clickerp_approvals', 'account', 'sale', 'purchase', 'stock'],
    'data': [
        'security/security.xml',
        'security/ir.access.csv',
        'data/data.xml',
        'views/anomaly_views.xml',
        'views/agent_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_ai_native/static/src/**/*'],
    },
    'installable': True,
    'application': False,
}
