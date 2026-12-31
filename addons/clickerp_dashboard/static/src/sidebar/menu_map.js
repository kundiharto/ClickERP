/** Peta tampilan sidebar: kelompok, ikon, dan nama menu. BUKAN daftar menu: yang muncul hanya menu utama yang dikirim
 *  server untuk pengguna ini (modul terpasang dan berhak). Menu yang belum dipetakan masuk "Lainnya" dengan ikon umum. */
export const GROUPS = [
    { id: "main", label: "Utama", items: {
        "clickerp_dashboard.menu_root": ["house"],
        "clickerp_project.menu_root": ["circle-check"],
        "clickerp_insights.menu_root": ["lightbulb"],
        "spreadsheet_dashboard.spreadsheet_dashboard_menu_root": ["chart-column", "Analitik"],
        "account.menu_finance_reports": ["file-chart-column", "Laporan"],
    } },
    { id: "sales", label: "Penjualan & Pemasaran", items: {
        "crm.crm_menu_root": ["handshake"],
        "sale.sale_menu_root": ["shopping-bag", "Penjualan"],
        "clickerp_sales_marketing_report.menu_root": ["trending-up", "Laporan Penjualan"],
        "clickerp_subscriptions.menu_root": ["repeat"],
        "contacts.menu_contacts": ["contact"],
        "clickerp_pi_core.menu_pi_root": ["lightbulb"],
        "clickerp_publish.menu_root": ["globe"],
        "clickerp_marketing_automation.menu_ma_root": ["megaphone"],
        "mass_mailing.mass_mailing_menu_root": ["mail"],
        "mass_mailing_sms.mass_mailing_sms_menu_root": ["smartphone"],
        "survey.menu_surveys": ["clipboard-list"],
        "utm.menu_link_tracker_root": ["link"],
    } },
    { id: "operation", label: "Operasional", items: {
        "purchase.menu_purchase_root": ["shopping-cart", "Pembelian"],
        "stock.menu_stock_root": ["boxes"],
        "clickerp_barcode.menu_barcode_root": ["scan-barcode"],
        "mrp.menu_mrp_root": ["factory"],
        "clickerp_quality.menu_quality_root": ["shield-check"],
        "maintenance.menu_maintenance_title": ["wrench"],
    } },
    { id: "finance", label: "Keuangan", items: {
        "account.menu_finance": ["landmark", "Keuangan & Akuntansi"],
        "hr_expense.menu_hr_expense_root": ["credit-card"],
    } },
    { id: "people", label: "SDM", items: {
        "hr.menu_hr_root": ["users"],
        "hr_attendance.menu_hr_attendance_root": ["clock"],
        "hr_holidays.menu_hr_holidays_root": ["calendar-off"],
        "clickerp_payroll.menu_payroll_root": ["wallet"],
        "clickerp_appraisals.menu_appraisal_root": ["star"],
        "clickerp_performance.menu_root": ["activity"],
        "hr_recruitment.menu_hr_recruitment_root": ["user-plus"],
    } },
    { id: "service", label: "Proyek & Layanan", items: {
        "project.menu_main_pm": ["folder-kanban", "Proyek"],
        "project_todo.menu_todo_todos": ["list-todo", "Daftar Tugas"],
        "clickerp_planning.menu_planning_root": ["calendar-range"],
        "clickerp_helpdesk.menu_helpdesk_root": ["life-buoy"],
        "clickerp_field_service.menu_fsm_root": ["map-pin"],
        "clickerp_appointment.menu_appointment_root": ["calendar-clock"],
    } },
    { id: "office", label: "Komunikasi & Dokumen", items: {
        "mail.menu_root_discuss": ["message-circle"],
        "clickerp_wa_hub.menu_wa_root": ["message-square"],
        "calendar.mail_menu_calendar": ["calendar-days"],
        "clickerp_approvals.menu_approval_root": ["stamp"],
        "clickerp_documents.menu_documents_root": ["folder-open"],
        "clickerp_sign.menu_sign_root": ["signature"],
        "clickerp_knowledge.menu_knowledge_root": ["book-open"],
        "clickerp_help.menu_root": ["circle-help"],
    } },
    { id: "system", label: "Sistem", items: {
        "clickerp_setup.menu_root": ["clipboard-list"],
        "clickerp_ai.menu_ai_root": ["sparkles"],
        "clickerp_studio.menu_studio_root": ["puzzle"],
        "base.menu_management": ["layout-grid"],
        "base.menu_tests": ["flask-conical"],
    } },
];
/** Ditampilkan tetap di kaki sidebar. */
export const FOOTER = { "base.menu_administration": ["settings"] };
export const FALLBACK_ICON = "box";
