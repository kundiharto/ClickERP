---
id: ITM-L4-02
title: "Memeriksa perubahan data yang diusulkan asisten AI"
summary: "Baca data apa saja yang berubah lewat AI, siapa yang menyetujuinya, dan batalkan yang salah."
primary_role: it-markom
related_roles: [manajer-direksi]
department: "Penjualan & Pemasaran"
level: L4
category: control_strategy
modules: [clickerp_ai, clickerp_ai_native]
menu_paths:
  - "AI ▸ Log Audit"
  - "AI ▸ Usulan Tindakan"
  - "AI ▸ Paket Tindakan"
  - "AI ▸ Kebijakan Agen"
deep_links:
  - label: "Buka Log Audit"
    url: "/odoo/action-clickerp_ai.action_ai_log"
    required_permissions: [account.group_account_basic, account.group_account_invoice, account.group_account_manager, account.group_account_readonly, account.group_account_user, analytic.group_analytic_accounting, base.default_user_group, base.group_erp_manager, base.group_partner_manager, base.group_system, base.group_user, clickerp_address.group_address_admin, clickerp_appraisals.group_appraisal_manager, clickerp_appraisals.group_appraisal_user, clickerp_barcode.group_barcode_manager, clickerp_barcode.group_barcode_user, clickerp_customer_calibration.group_issuer, clickerp_customer_protection.group_owner_approver, clickerp_help.group_help_manager, clickerp_helpdesk.group_helpdesk_manager, clickerp_insights.group_insight_admin, clickerp_insights.group_insight_org, clickerp_insights.group_insight_rule, clickerp_l10n_id_tax.group_tax_manager, clickerp_l10n_id_tax.group_tax_user, clickerp_marketing_automation.group_marketing_automation_manager, clickerp_marketing_automation.group_marketing_automation_user, clickerp_mcp.group_mcp_user, clickerp_money_control.group_money_payer, clickerp_money_control.group_money_verifier, clickerp_partner_dedupe.group_partner_dedupe_manager, clickerp_payroll.group_payroll_manager, clickerp_payroll.group_payroll_user, clickerp_performance.group_kpi_adjustments, clickerp_performance.group_kpi_admin, clickerp_performance.group_kpi_calendars, clickerp_performance.group_kpi_capacity, clickerp_performance.group_kpi_org, clickerp_performance.group_kpi_policies, clickerp_performance.group_kpi_reviews, clickerp_performance.group_kpi_targets, clickerp_performance.group_kpi_team, clickerp_pi_content.group_pi_content_manager, clickerp_pi_core.group_pi_content, clickerp_pi_core.group_pi_cost, clickerp_pi_core.group_pi_create_product, clickerp_pi_core.group_pi_creative, clickerp_pi_core.group_pi_finance, clickerp_pi_core.group_pi_governance_admin, clickerp_pi_core.group_pi_override_approver, clickerp_pi_core.group_pi_pricing_approver, clickerp_pi_core.group_pi_product_admin, clickerp_pi_core.group_pi_purchasing, clickerp_pi_core.group_pi_sales, clickerp_pi_core.group_pi_technical, clickerp_pi_core.group_pi_user, clickerp_pi_creative.group_pi_creative_manager, clickerp_pi_measure.group_pi_self_verify, clickerp_pi_pricing.group_discount_approver, clickerp_product_dedupe.group_product_dedupe_manager, clickerp_quality.group_quality_manager, clickerp_quality.group_quality_user, clickerp_quotation.group_pick_salesperson, clickerp_roles.group_business_view, clickerp_roles.group_employee_self, clickerp_roles.group_expense_supervisor, clickerp_roles.group_sale_edit_all, clickerp_roles.role_accountant, clickerp_roles.role_admin, clickerp_roles.role_director, clickerp_roles.role_finance_manager, clickerp_roles.role_hr, clickerp_roles.role_hr_manager, clickerp_roles.role_production, clickerp_roles.role_production_manager, clickerp_roles.role_sales, clickerp_roles.role_sales_admin, clickerp_roles.role_sales_manager, clickerp_roles.role_service, clickerp_roles.role_service_manager, clickerp_roles.role_supply, clickerp_roles.role_supply_manager, clickerp_roles.role_warehouse, clickerp_sale_control.group_terms_approver, clickerp_sales_attribution.group_approver, clickerp_sales_marketing_report.group_admin, clickerp_sales_marketing_report.group_export, clickerp_sales_marketing_report.group_lock, clickerp_sales_marketing_report.group_org, clickerp_sales_marketing_report.group_self, clickerp_sales_marketing_report.group_targets, clickerp_smartfill.group_smartfill_manager, clickerp_subscriptions.group_subscription_manager, clickerp_subscriptions.group_subscription_user, clickerp_wa_hub.group_cs_summary, clickerp_wa_hub.group_wa_delete_dispatch_log, clickerp_wa_hub.group_wa_manager, hr.group_hr_manager, hr.group_hr_user, hr_attendance.group_hr_attendance_manager, hr_attendance.group_hr_attendance_own, hr_attendance.group_hr_attendance_user, hr_expense.group_hr_expense_manager, hr_expense.group_hr_expense_team_approver, hr_expense.group_hr_expense_user, hr_holidays.group_hr_holidays_employee, hr_holidays.group_hr_holidays_manager, hr_holidays.group_hr_holidays_responsible, hr_holidays.group_hr_holidays_user, hr_recruitment.group_hr_recruitment_interviewer, hr_recruitment.group_hr_recruitment_manager, hr_recruitment.group_hr_recruitment_user, mail.group_mail_canned_response_admin, maintenance.group_equipment_manager, mass_mailing.group_mass_mailing_user, mrp.group_mrp_manager, mrp.group_mrp_user, product.group_product_manager, project.group_project_manager, project.group_project_user, purchase.group_purchase_manager, purchase.group_purchase_user, sales_team.group_sale_manager, sales_team.group_sale_salesman, sales_team.group_sale_salesman_all_leads, spreadsheet_dashboard.group_dashboard_manager, stock.group_stock_manager, stock.group_stock_user, website.group_website_designer, website.group_website_restricted_editor]
  - label: "Buka Usulan Tindakan"
    url: "/odoo/action-clickerp_ai.action_ai_action"
    required_permissions: [account.group_account_basic, account.group_account_invoice, account.group_account_manager, account.group_account_readonly, account.group_account_user, analytic.group_analytic_accounting, base.default_user_group, base.group_erp_manager, base.group_partner_manager, base.group_system, base.group_user, clickerp_address.group_address_admin, clickerp_appraisals.group_appraisal_manager, clickerp_appraisals.group_appraisal_user, clickerp_barcode.group_barcode_manager, clickerp_barcode.group_barcode_user, clickerp_customer_calibration.group_issuer, clickerp_customer_protection.group_owner_approver, clickerp_help.group_help_manager, clickerp_helpdesk.group_helpdesk_manager, clickerp_insights.group_insight_admin, clickerp_insights.group_insight_org, clickerp_insights.group_insight_rule, clickerp_l10n_id_tax.group_tax_manager, clickerp_l10n_id_tax.group_tax_user, clickerp_marketing_automation.group_marketing_automation_manager, clickerp_marketing_automation.group_marketing_automation_user, clickerp_mcp.group_mcp_user, clickerp_money_control.group_money_payer, clickerp_money_control.group_money_verifier, clickerp_partner_dedupe.group_partner_dedupe_manager, clickerp_payroll.group_payroll_manager, clickerp_payroll.group_payroll_user, clickerp_performance.group_kpi_adjustments, clickerp_performance.group_kpi_admin, clickerp_performance.group_kpi_calendars, clickerp_performance.group_kpi_capacity, clickerp_performance.group_kpi_org, clickerp_performance.group_kpi_policies, clickerp_performance.group_kpi_reviews, clickerp_performance.group_kpi_targets, clickerp_performance.group_kpi_team, clickerp_pi_content.group_pi_content_manager, clickerp_pi_core.group_pi_content, clickerp_pi_core.group_pi_cost, clickerp_pi_core.group_pi_create_product, clickerp_pi_core.group_pi_creative, clickerp_pi_core.group_pi_finance, clickerp_pi_core.group_pi_governance_admin, clickerp_pi_core.group_pi_override_approver, clickerp_pi_core.group_pi_pricing_approver, clickerp_pi_core.group_pi_product_admin, clickerp_pi_core.group_pi_purchasing, clickerp_pi_core.group_pi_sales, clickerp_pi_core.group_pi_technical, clickerp_pi_core.group_pi_user, clickerp_pi_creative.group_pi_creative_manager, clickerp_pi_measure.group_pi_self_verify, clickerp_pi_pricing.group_discount_approver, clickerp_product_dedupe.group_product_dedupe_manager, clickerp_quality.group_quality_manager, clickerp_quality.group_quality_user, clickerp_quotation.group_pick_salesperson, clickerp_roles.group_business_view, clickerp_roles.group_employee_self, clickerp_roles.group_expense_supervisor, clickerp_roles.group_sale_edit_all, clickerp_roles.role_accountant, clickerp_roles.role_admin, clickerp_roles.role_director, clickerp_roles.role_finance_manager, clickerp_roles.role_hr, clickerp_roles.role_hr_manager, clickerp_roles.role_production, clickerp_roles.role_production_manager, clickerp_roles.role_sales, clickerp_roles.role_sales_admin, clickerp_roles.role_sales_manager, clickerp_roles.role_service, clickerp_roles.role_service_manager, clickerp_roles.role_supply, clickerp_roles.role_supply_manager, clickerp_roles.role_warehouse, clickerp_sale_control.group_terms_approver, clickerp_sales_attribution.group_approver, clickerp_sales_marketing_report.group_admin, clickerp_sales_marketing_report.group_export, clickerp_sales_marketing_report.group_lock, clickerp_sales_marketing_report.group_org, clickerp_sales_marketing_report.group_self, clickerp_sales_marketing_report.group_targets, clickerp_smartfill.group_smartfill_manager, clickerp_subscriptions.group_subscription_manager, clickerp_subscriptions.group_subscription_user, clickerp_wa_hub.group_cs_summary, clickerp_wa_hub.group_wa_delete_dispatch_log, clickerp_wa_hub.group_wa_manager, hr.group_hr_manager, hr.group_hr_user, hr_attendance.group_hr_attendance_manager, hr_attendance.group_hr_attendance_own, hr_attendance.group_hr_attendance_user, hr_expense.group_hr_expense_manager, hr_expense.group_hr_expense_team_approver, hr_expense.group_hr_expense_user, hr_holidays.group_hr_holidays_employee, hr_holidays.group_hr_holidays_manager, hr_holidays.group_hr_holidays_responsible, hr_holidays.group_hr_holidays_user, hr_recruitment.group_hr_recruitment_interviewer, hr_recruitment.group_hr_recruitment_manager, hr_recruitment.group_hr_recruitment_user, mail.group_mail_canned_response_admin, maintenance.group_equipment_manager, mass_mailing.group_mass_mailing_user, mrp.group_mrp_manager, mrp.group_mrp_user, product.group_product_manager, project.group_project_manager, project.group_project_user, purchase.group_purchase_manager, purchase.group_purchase_user, sales_team.group_sale_manager, sales_team.group_sale_salesman, sales_team.group_sale_salesman_all_leads, spreadsheet_dashboard.group_dashboard_manager, stock.group_stock_manager, stock.group_stock_user, website.group_website_designer, website.group_website_restricted_editor]
  - label: "Buka Paket Tindakan"
    url: "/odoo/action-clickerp_ai_native.action_plans"
    required_permissions: [account.group_account_basic, account.group_account_invoice, account.group_account_manager, account.group_account_readonly, account.group_account_user, analytic.group_analytic_accounting, base.default_user_group, base.group_erp_manager, base.group_partner_manager, base.group_system, base.group_user, clickerp_address.group_address_admin, clickerp_appraisals.group_appraisal_manager, clickerp_appraisals.group_appraisal_user, clickerp_barcode.group_barcode_manager, clickerp_barcode.group_barcode_user, clickerp_customer_calibration.group_issuer, clickerp_customer_protection.group_owner_approver, clickerp_help.group_help_manager, clickerp_helpdesk.group_helpdesk_manager, clickerp_insights.group_insight_admin, clickerp_insights.group_insight_org, clickerp_insights.group_insight_rule, clickerp_l10n_id_tax.group_tax_manager, clickerp_l10n_id_tax.group_tax_user, clickerp_marketing_automation.group_marketing_automation_manager, clickerp_marketing_automation.group_marketing_automation_user, clickerp_mcp.group_mcp_user, clickerp_money_control.group_money_payer, clickerp_money_control.group_money_verifier, clickerp_partner_dedupe.group_partner_dedupe_manager, clickerp_payroll.group_payroll_manager, clickerp_payroll.group_payroll_user, clickerp_performance.group_kpi_adjustments, clickerp_performance.group_kpi_admin, clickerp_performance.group_kpi_calendars, clickerp_performance.group_kpi_capacity, clickerp_performance.group_kpi_org, clickerp_performance.group_kpi_policies, clickerp_performance.group_kpi_reviews, clickerp_performance.group_kpi_targets, clickerp_performance.group_kpi_team, clickerp_pi_content.group_pi_content_manager, clickerp_pi_core.group_pi_content, clickerp_pi_core.group_pi_cost, clickerp_pi_core.group_pi_create_product, clickerp_pi_core.group_pi_creative, clickerp_pi_core.group_pi_finance, clickerp_pi_core.group_pi_governance_admin, clickerp_pi_core.group_pi_override_approver, clickerp_pi_core.group_pi_pricing_approver, clickerp_pi_core.group_pi_product_admin, clickerp_pi_core.group_pi_purchasing, clickerp_pi_core.group_pi_sales, clickerp_pi_core.group_pi_technical, clickerp_pi_core.group_pi_user, clickerp_pi_creative.group_pi_creative_manager, clickerp_pi_measure.group_pi_self_verify, clickerp_pi_pricing.group_discount_approver, clickerp_product_dedupe.group_product_dedupe_manager, clickerp_quality.group_quality_manager, clickerp_quality.group_quality_user, clickerp_quotation.group_pick_salesperson, clickerp_roles.group_business_view, clickerp_roles.group_employee_self, clickerp_roles.group_expense_supervisor, clickerp_roles.group_sale_edit_all, clickerp_roles.role_accountant, clickerp_roles.role_admin, clickerp_roles.role_director, clickerp_roles.role_finance_manager, clickerp_roles.role_hr, clickerp_roles.role_hr_manager, clickerp_roles.role_production, clickerp_roles.role_production_manager, clickerp_roles.role_sales, clickerp_roles.role_sales_admin, clickerp_roles.role_sales_manager, clickerp_roles.role_service, clickerp_roles.role_service_manager, clickerp_roles.role_supply, clickerp_roles.role_supply_manager, clickerp_roles.role_warehouse, clickerp_sale_control.group_terms_approver, clickerp_sales_attribution.group_approver, clickerp_sales_marketing_report.group_admin, clickerp_sales_marketing_report.group_export, clickerp_sales_marketing_report.group_lock, clickerp_sales_marketing_report.group_org, clickerp_sales_marketing_report.group_self, clickerp_sales_marketing_report.group_targets, clickerp_smartfill.group_smartfill_manager, clickerp_subscriptions.group_subscription_manager, clickerp_subscriptions.group_subscription_user, clickerp_wa_hub.group_cs_summary, clickerp_wa_hub.group_wa_delete_dispatch_log, clickerp_wa_hub.group_wa_manager, hr.group_hr_manager, hr.group_hr_user, hr_attendance.group_hr_attendance_manager, hr_attendance.group_hr_attendance_own, hr_attendance.group_hr_attendance_user, hr_expense.group_hr_expense_manager, hr_expense.group_hr_expense_team_approver, hr_expense.group_hr_expense_user, hr_holidays.group_hr_holidays_employee, hr_holidays.group_hr_holidays_manager, hr_holidays.group_hr_holidays_responsible, hr_holidays.group_hr_holidays_user, hr_recruitment.group_hr_recruitment_interviewer, hr_recruitment.group_hr_recruitment_manager, hr_recruitment.group_hr_recruitment_user, mail.group_mail_canned_response_admin, maintenance.group_equipment_manager, mass_mailing.group_mass_mailing_user, mrp.group_mrp_manager, mrp.group_mrp_user, product.group_product_manager, project.group_project_manager, project.group_project_user, purchase.group_purchase_manager, purchase.group_purchase_user, sales_team.group_sale_manager, sales_team.group_sale_salesman, sales_team.group_sale_salesman_all_leads, spreadsheet_dashboard.group_dashboard_manager, stock.group_stock_manager, stock.group_stock_user, website.group_website_designer, website.group_website_restricted_editor]
  - label: "Buka Kebijakan Agen"
    url: "/odoo/action-clickerp_ai_native.action_policy"
    required_permissions: [clickerp_ai_native.group_analyst]
tags: [ai, log audit, usulan, persetujuan, agen]
required_permissions: [base.group_system]
visibility: admin_only
status: verified
sandbox_anchor: "Log berisi percakapan contoh. Setujui satu usulan kecil bila belum ada perubahan data."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_ai/models/ai_core.py
  - addons/clickerp_ai/views/ai_views.xml
  - addons/clickerp_ai_native/views/agent_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Administrator | Memeriksa log, membatasi agen, dan melapor |
| Pemilik usulan | Menyetujui, menolak, atau membatalkan usulannya sendiri |
| Manajer | Menentukan pekerjaan apa yang boleh diusulkan AI |

**Dipakai saat** manajemen bertanya data apa yang berubah lewat AI, atau setiap bulan sebagai pemeriksaan rutin. **Hasil akhirnya** daftar perubahan beserta orang yang bertanggung jawab atasnya.

## 2. Skenario Lapangan

Sebuah pesanan terkonfirmasi, padahal salesnya merasa tidak pernah menekan tombolnya. Ternyata ia menyetujui satu paket usulan AI berisi lima pesanan tanpa membaca isinya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Masuk sebagai Administrator dan buka **AI ▸ Log Audit**.
2. Pakai saringan **Perubahan data**. Bila kosong, minta satu orang mencoba menyetujui satu usulan kecil lebih dulu.
3. Klik satu baris. Baca **Yang dilakukan** dan **Hasil**, lalu klik **Buka Dokumen**.

## 4. Langkah Penyelesaian & Titik Estafet

**Pemeriksaan bulanan oleh Administrator**

1. Buka **AI ▸ Log Audit**, lalu pakai saringan **Perubahan data**. Kelompokkan menurut **Pengguna**.
2. Klik baris yang tidak biasa. **Yang dilakukan** menyebut dokumen dan nilai barunya, dan **Buka Dokumen** membawa Anda ke sana.
3. Pakai saringan **Galat/ditolak**. Penolakan yang berulang biasanya berarti ada orang yang meminta di luar haknya.
4. Cari jenis **Agen berjalan otomatis**. Bila ada, cocokkan dengan aturannya di **AI ▸ Kebijakan Agen**.

> **Estafet ke pemilik usulan:** untuk baris yang meragukan, tanyakan alasannya. Usulannya ada di **AI ▸ Usulan Tindakan** atau **AI ▸ Paket Tindakan** milik orang itu.

5. **Pemilik usulan:** bila hasilnya salah, klik **Batalkan Hasilnya** pada usulan itu, atau **Batalkan** pada paketnya. Lalu periksa dokumennya.

> **Estafet ke Manajer:** sampaikan jumlah perubahan, yang dibatalkan, dan yang belum bisa dijelaskan.

**Kebiasaan untuk semua orang**

6. Baca isi usulan sebelum mengklik **Setujui & Jalankan**. Yang menyetujui bertanggung jawab atas hasilnya.
7. Klik **Tolak** bila ragu, lalu kerjakan sendiri di dokumennya.

## 5. Aturan & Guardrail di Balik Layar

- **AI mengusulkan, orang yang menyetujui.** Usulan dijalankan dengan hak akses pemiliknya, jadi tidak bisa melebihi haknya.
- **Setiap orang hanya melihat usulan dan log miliknya.** Administrator bisa membaca semua log.
- **Administrator membaca rincian usulan orang lain lewat log,** tetapi tidak bisa menyetujui, menolak, atau melihat percakapannya.
- **Rincian mengikuti hak baca.** Usulan yang memuat data yang tidak boleh dibaca administrator hanya menyebut jenis datanya dan siapa yang bisa ditanya.
- **Log tidak bisa dihapus siapa pun,** termasuk Administrator.
- **Paket dijalankan sekaligus.** Bila satu langkah gagal, semuanya batal.
- **Yang bisa dibatalkan terbatas** pada konfirmasi pesanan dan posting faktur. Perubahan lain diperbaiki di dokumennya.
- **Agen otomatis tidak bisa dinyalakan sembarangan.** Perlu saklar umum, akun layanan khusus yang bukan administrator, serta batas nominal, jumlah data, dan langkah per hari.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Rincian di log tidak ditampilkan | Datanya di luar hak baca Anda | Tanyakan kepada orang yang disebut di sana |
| Rincian di log sudah tidak ada | Pemiliknya menghapus percakapannya | Pakai **Hasil** di log dan riwayat dokumennya |
| Hasil tidak bisa dibatalkan | Jenis perubahannya tidak didukung, atau dokumennya sudah dilanjutkan | Perbaiki di dokumennya dengan cara biasa |
| Kebijakan otomatis ditolak saat disimpan | Akun layanannya kosong atau punya hak administrator | Buat akun khusus dengan hak seperlunya |
| Banyak perubahan yang tidak dikenali | Ada kebijakan agen yang terlalu longgar | Ubah kebijakannya menjadi **Mati**, lalu periksa satu per satu |
| Pemilik usulan sudah keluar | Akunnya diarsipkan | Buka barisnya di **Log Audit**; rinciannya tetap terbaca |

## 7. Checklist Selesai dengan Benar

- [ ] Semua perubahan data bulan ini punya penanggung jawab.
- [ ] Penolakan yang berulang sudah ditanyakan ke orangnya.
- [ ] Setiap kebijakan agen yang menyala masih dibutuhkan, dan batasnya masih wajar.
