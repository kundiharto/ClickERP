{
    'name': 'ClickERP — Barcode',
    'summary': 'Antarmuka pemindaian operasi stok: penerimaan, pengiriman, transfer internal, konsumsi MO, hitung stok, label',
    'description': 'Setara aplikasi Barcode (Odoo Enterprise) yang dibangun dari nol di atas Inventori & Manufaktur Community. '
                   'Pemindai keyboard-wedge, kamera (BarcodeDetector), GS1-128 dasar, lot/serial, paket, backorder, penyesuaian inventaris.',
    'version': '20.0.0.5.0',
    'category': 'Supply Chain/Inventory',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['stock', 'mrp', 'barcodes', 'clickerp_smartfill'],
    'data': [
        'security/barcode_security.xml',
        'security/ir.access.csv',
        'report/barcode_reports.xml',
        'views/barcode_views.xml',
        'views/stock_quant_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'clickerp_barcode/static/src/scss/*.scss',
            'clickerp_barcode/static/src/js/*.js',
            'clickerp_barcode/static/src/xml/*.xml',
        ],
    },
    'application': True,
    'installable': True,
}
