{
    'name': 'ClickERP — Dashboard Utama',
    'summary': 'Halaman ringkasan lintas modul: sidebar, KPI, grafik kinerja, aktivitas terbaru, produk dan pelanggan teratas, menurut hak akses',
    'description': 'Lapisan tampilan baca-saja di atas laporan dan dokumen modul yang terpasang. Yang disimpan hanya susunan kartu tiap pengguna; tidak menambah hak akses. '
                   'Widget dan sudut pandang mengikuti modul yang terpasang dan izin pengguna. Dokumentasi: docs/dashboard.md.',
    'version': '20.0.0.3.1',
    'category': 'Productivity',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['web', 'mail', 'clickerp_theme', 'clickerp_guide', 'clickerp_insights'],
    'data': ['views/menus.xml'],
    'assets': {
        'web.assets_backend': ['clickerp_dashboard/static/src/**/*'],
        'web.assets_unit_tests': ['clickerp_dashboard/static/tests/**/*.test.js'],
    },
    'installable': True,
    'application': True,
}
