{
    'name': 'ClickERP — Pemeriksaan Mutu di Barcode',
    'summary': 'Pemeriksaan mutu diisi langsung dari layar pindai, dan barang gagal masuk karantina tanpa pindah layar',
    'description': 'Pemeriksaan wajib tetap wajib dan tetap mencatat siapa yang mengisinya.',
    'version': '20.0.0.2.0',
    'category': 'Supply Chain/Inventory',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_barcode', 'clickerp_quality'],
    'assets': {
        'web.assets_backend': ['clickerp_barcode_quality/static/src/**/*'],
    },
    'installable': True,
    'auto_install': True,
}
