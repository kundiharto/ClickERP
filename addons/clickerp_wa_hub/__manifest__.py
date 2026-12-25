{
    'name': 'ClickERP — WhatsApp (OmniCRM)',
    'summary': 'Kirim penawaran dan faktur lewat WhatsApp dari nomor yang tepat, dengan hak akses tiga sumbu, delegasi cuti, dan log yang tidak dapat diubah',
    'description': 'Izin efektif = akses dokumen ClickERP ∩ izin pengguna atas nomor ∩ cakupan nomor. Nomor dan template terpilih sendiri dengan aturan pasti tanpa AI. '
                   'Pesan masuk antrean transaksional lalu diteruskan ke OmniCRM atas nama pengirimnya. Isi percakapan tetap di OmniCRM.',
    'version': '20.0.0.3.0',
    'category': 'Sales/WhatsApp',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['sale_management', 'account', 'crm', 'portal', 'clickerp_guide', 'clickerp_brand', 'clickerp_smartfill', 'clickerp_ai', 'clickerp_partner_dedupe'],
    'data': [
        'security/wa_security.xml',
        'security/ir.access.csv',
        'data/binding_data.xml',
        'data/template_data.xml',
        'data/cron_data.xml',
        'views/composer_views.xml',
        'views/document_views.xml',
        'views/admin_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'assets': {
        'web.assets_backend': ['clickerp_wa_hub/static/src/**/*'],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': True,
}
