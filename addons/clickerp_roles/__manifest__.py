{
    'name': 'ClickERP — Peran & Integrasi Lintas Modul',
    'summary': 'Paket peran pengguna lintas modul (Akuntan, Staf Penjualan, Staf SDM, Agen Layanan, dst.) dan uji integrasi lintas modul',
    'description': 'Satu grup peran mengaktifkan kumpulan grup modul yang sesuai sehingga pengguna baru cukup diberi satu peran. '
                   'Modul ini juga memuat tes integrasi lintas modul (matriks izin, isolasi perusahaan, audit AI).',
    'version': '20.0.0.1.0',
    'category': 'Hidden/Tools',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': [
        'clickerp_account_reports', 'clickerp_account_asset', 'clickerp_account_budget', 'clickerp_account_closing',
        'clickerp_account_deferred', 'clickerp_l10n_id_tax', 'clickerp_account_followup', 'clickerp_account_loan', 'clickerp_bank_reconcile',
        'clickerp_payment_batch', 'clickerp_invoice_ai', 'clickerp_payroll', 'clickerp_appraisals', 'clickerp_planning',
        'clickerp_mrp_panel', 'clickerp_plm', 'clickerp_mrp_mps', 'clickerp_documents', 'clickerp_sign',
        'clickerp_spreadsheet', 'clickerp_approvals', 'clickerp_knowledge', 'clickerp_helpdesk', 'clickerp_appointment',
        'clickerp_field_service', 'clickerp_marketing_automation', 'clickerp_insights', 'clickerp_studio', 'clickerp_quality',
        'clickerp_barcode', 'clickerp_ai_native', 'clickerp_subscriptions', 'clickerp_pi_core', 'clickerp_pi_inquiry', 'clickerp_pi_sourcing', 'clickerp_pi_dossier', 'clickerp_pi_creative', 'clickerp_pi_content', 'clickerp_pi_analytics', 'clickerp_pi_pricing', 'clickerp_smartfill', 'sale_management', 'purchase', 'stock', 'crm',
    ],
    'data': [
        'security/roles.xml',
        'data/integration_data.xml',
        'data/portal_entries.xml',
        'views/adoption_views.xml',
        'views/settings_menu.xml',
        'data/guide.xml',
    ],
    'installable': True,
    'application': False,
}
