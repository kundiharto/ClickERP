{
    'name': 'ClickERP — Tanda Tangan Elektronik (Sign)',
    'summary': 'Permintaan tanda tangan: templat bidang, banyak penandatangan berurutan, OTP email, jejak audit berantai hash, sertifikat penyelesaian',
    'description': 'Setara aplikasi Sign Odoo 20 (Enterprise), dibangun dari nol. CATATAN HUKUM: ini tanda tangan elektronik TIDAK tersertifikasi (bukan PSrE); '
                   'kekuatan pembuktiannya perlu ditelaah untuk tiap jenis dokumen.',
    'version': '20.0.0.6.0',
    'category': 'Productivity/Sign',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_documents', 'portal', 'mail'],
    'data': [
        'security/sign_security.xml',
        'security/ir.access.csv',
        'data/sign_data.xml',
        'data/mail_templates.xml',
        'views/template_views.xml',
        'views/request_views.xml',
        'views/document_views.xml',
        'wizard/wizard_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_sign/static/src/placement/*'],
        'web.assets_unit_tests': ['clickerp_sign/static/tests/**/*.test.js'],
    },
    'installable': True,
    'application': True,
}
