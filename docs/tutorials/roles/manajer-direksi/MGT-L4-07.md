---
id: MGT-L4-07
title: "Membuat aturan peringatan sendiri dan mengujinya dulu"
summary: "Duplikat aturan yang mirip, uji pada data nyata tanpa mengirim apa pun, baru nyalakan."
primary_role: manajer-direksi
related_roles: [it-markom, hr-ga]
department: "Manajemen"
level: L4
category: control_strategy
modules: [clickerp_insights]
menu_paths:
  - "Insights ▸ Aturan"
  - "Insights ▸ Rekomendasi"
  - "Insights ▸ Konfigurasi ▸ Bidang dan Pemilik Proses"
deep_links:
  - label: "Buka Aturan"
    url: "/odoo/action-clickerp_insights.action_insight_rule"
    required_permissions: [clickerp_insights.group_insight_rule]
  - label: "Buka Rekomendasi"
    url: "/odoo/action-clickerp_insights.action_page_inbox"
    required_permissions: [base.group_user]
  - label: "Buka Bidang dan Pemilik Proses"
    url: "/odoo/action-clickerp_insights.action_insight_domain"
    required_permissions: [clickerp_insights.group_insight_admin]
tags: [insights, aturan, peringatan, uji]
required_permissions: [clickerp_insights.group_insight_rule]
visibility: role_restricted
status: verified
sandbox_anchor: "Aturan bawaan di Insights bisa diduplikat untuk latihan."
last_verified_at: "2026-12-27"
friction_level: moderate
current_step_count: 9
automation_potential: none
friction_refs: [FRIC-INS-02]
key_buttons: []
evidence_files:
  - addons/clickerp_insights/models/rule.py
  - addons/clickerp_insights/views/rule_views.xml
  - addons/clickerp_insights/views/config_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer pemilik bidang | Menulis syarat, mengujinya, dan menyalakan aturan |
| Direktur atau Administrator | Menunjuk pemilik setiap bidang |
| Penerima | Menindaklanjuti atau mengabaikan rekomendasinya |

**Dipakai saat** ada kejadian khusus yang selalu terlambat diketahui. **Hasil akhirnya** satu aturan yang mengingatkan orang yang tepat, tanpa membanjiri yang lain.

## 2. Skenario Lapangan

Seorang manajer ingin tahu setiap ada penawaran besar yang belum dijawab. Aturan pertamanya tidak diuji, dan pagi itu setiap sales menerima puluhan peringatan. Besoknya semua orang berhenti membacanya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Masuk sebagai Direktur dan buka **Insights ▸ Aturan**.
2. Pilih aturan yang mirip dengan kebutuhan Anda, lalu duplikat. Salinannya selalu mulai sebagai draf.
3. Klik **Buat Contoh Uji**, lalu **Coba pada Data Nyata**. Baca jumlah hasilnya tanpa mengaktifkannya.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Direktur:** buka **Insights ▸ Konfigurasi ▸ Bidang dan Pemilik Proses**, lalu isi **Pemilik Proses** pada bidangnya. Ini cukup sekali, dan wajib sebelum manajer lain bisa membuat aturan.

> **Estafet ke Manajer pemilik bidang:** Anda sekarang bisa membuat aturan untuk bidang itu.

2. **Manajer:** buka **Insights ▸ Aturan** dan duplikat aturan yang paling mirip. Ini lebih aman daripada mulai dari kosong.
3. **Manajer:** isi tab **Syarat**. Mulai dari syarat yang ketat, misalnya nilai besar dan sudah lewat beberapa hari.
4. **Manajer:** isi tab **Kalimat**. Tulis apa yang terjadi dan apa yang harus dilakukan, bukan hanya angkanya.
5. **Manajer:** isi tab **Penerima dan Tindakan**. Pilih orang yang bisa menyelesaikannya.
6. **Manajer:** klik **Buat Contoh Uji**, lalu jalankan. Semua kasus ujinya harus lulus.
7. **Manajer:** klik **Coba pada Data Nyata**. Bila hasilnya lebih dari yang sanggup dikerjakan seminggu, perketat syaratnya.
8. **Manajer:** periksa tab **Waktu dan Batas**, lalu klik **Aktifkan**.

> **Estafet ke penerima:** kabari bahwa ada aturan baru, apa artinya, dan apa yang diharapkan. Rekomendasinya muncul di **Insights ▸ Rekomendasi**.

9. **Manajer:** dua minggu kemudian, tanyakan berapa yang berguna. Bila banyak yang diabaikan, klik **Jeda**, lalu perbaiki.

## 5. Aturan & Guardrail di Balik Layar

- **Yang belum boleh menyimpan diberi tahu sejak awal.** Peringatannya menyebut bidangnya dan siapa yang bisa menunjuk Anda.
- **Aturan tanpa syarat atau tanpa kasus uji tidak bisa diaktifkan.**
- **Mencoba pada data nyata tidak mengirim apa pun.** Hanya menghitung dokumen yang memenuhi syarat.
- **Perubahan pada aturan aktif belum berlaku** sampai diaktifkan lagi. Versi lama tetap berjalan sampai saat itu.
- **Ada batas bawaan** supaya tidak membanjiri: paling banyak 10 per orang, jeda 24 jam setelah selesai, dan diam 30 hari setelah diabaikan.
- **Setiap versi tersimpan** di **Riwayat Versi**. Klik **Pakai Lagi** untuk kembali ke versi lama.
- **Aturan yang pernah aktif tidak bisa dihapus,** hanya dihentikan, supaya riwayat peringatannya tetap bisa dijelaskan.
- **Aturan hanya mengingatkan.** Tidak ada dokumen yang berubah sendiri.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Muncul peringatan kuning di atas aturan baru | Anda belum menjadi **Pemilik Proses** di bidang itu | Hubungi salah satu orang yang disebut di peringatannya, sebelum mengisi aturan |
| **Aktifkan** ditolak | Syaratnya kosong atau belum ada kasus uji | Lengkapi, lalu klik **Buat Contoh Uji** |
| Tidak ada dokumen yang memenuhi syarat | Syaratnya terlalu ketat, atau memang belum terjadi | Longgarkan satu syarat, lalu coba lagi |
| Terlalu banyak peringatan | Syaratnya longgar | Klik **Jeda** hari itu juga, lalu perketat |
| Perubahan tidak terasa | Aturannya belum diaktifkan ulang | Klik **Aktifkan** setelah mengubah |

## 7. Checklist Selesai dengan Benar

- [ ] Semua kasus uji lulus.
- [ ] Jumlah hasil pada data nyata sanggup dikerjakan penerimanya.
- [ ] Penerimanya sudah diberi tahu sebelum aturan menyala.
- [ ] Ada tanggal untuk menilai apakah aturannya berguna.
