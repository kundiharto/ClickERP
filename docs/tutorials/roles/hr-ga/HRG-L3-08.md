---
id: HRG-L3-08
title: "Rencana perbaikan untuk karyawan yang kinerjanya turun"
summary: "Sepakati apa yang harus berubah, bantuannya apa, dan kapan ditinjau, sebelum berbicara tentang sanksi."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L3
category: edge_case
modules: [clickerp_performance, clickerp_appraisals]
menu_paths:
  - "Kinerja ▸ Penilaian ▸ Catatan Pendampingan"
  - "Kinerja ▸ Penilaian ▸ Rencana Perbaikan"
deep_links:
  - label: "Buka Catatan Pendampingan"
    url: "/odoo/action-clickerp_performance.action_coaching"
    required_permissions: [base.group_user]
  - label: "Buka Rencana Perbaikan"
    url: "/odoo/action-clickerp_performance.action_improvement"
    required_permissions: [base.group_user]
tags: [rencana perbaikan, pip, kinerja turun, pendampingan, coaching, evaluasi]
required_permissions: [clickerp_performance.group_kpi_team]
visibility: role_restricted
status: verified
sandbox_anchor: null
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 7
automation_potential: none
friction_refs: []
key_buttons: ["Buat Rencana Perbaikan", "Tandai sebagai Selesai"]
evidence_files:
  - addons/clickerp_performance/models/review.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Atasan langsung |
| **Dibantu oleh** | Staf SDM, yang menjaga prosesnya adil |
| **Dipakai saat** | Kinerjanya di bawah harapan selama beberapa minggu, dan bukan pelanggaran |
| **Yang harus sudah ada** | Contoh nyata dan angkanya, bukan kesan |
| **Hasil akhir** | Kinerjanya membaik, atau keputusan berikutnya punya dasar yang jelas |

## 2. Skenario Lapangan

Seorang sales biasanya cepat menindaklanjuti. Dua bulan terakhir separuh penawarannya tidak disentuh.

Atasannya kesal tetapi diam. Di akhir tahun nilainya jelek, dan ia merasa tidak pernah diberi tahu.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Rencana Perbaikan ▸ Baru**. Lihat isiannya: ukuran yang diperbaiki, tenggat, dan **Tinjau Lagi Pada**.
2. **Tinggalkan tanpa menyimpan.** Rencana yang tersimpan langsung bisa dibaca orangnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Kumpulkan dua atau tiga contoh nyata, dengan tanggal dan angkanya.
2. **Bicarakan empat mata dulu.** Tanyakan penyebabnya. Bisa jadi bebannya terlalu besar, alatnya kurang, atau ada masalah pribadi.
3. Buka **Catatan Pendampingan ▸ Baru**, lalu tulis hasil pembicaraannya.
4. Klik **Buat Rencana Perbaikan**. Isi ukuran yang diperbaiki, tenggat, dan **Tinjau Lagi Pada**.
5. Tulis di deskripsinya apa yang akan dilakukan karyawan **dan** apa yang akan dilakukan atasan untuk membantu.

> **Estafet ke SDM:** beri tahu bahwa rencananya sudah berjalan. SDM ikut di peninjauan pertama.

6. Tinjau tiap satu atau dua minggu. Isi kemajuan barunya, walau belum ada perubahan.
7. **Tercapai:** klik **Tandai sebagai Selesai**, dan katakan terima kasih. **Tidak tercapai:** bahas pilihan lain bersama SDM, misalnya pindah tugas.

## 5. Aturan & Guardrail di Balik Layar

- **Karyawannya bisa membaca rencananya.** Rekan kerjanya tidak.
- **Ini bukan sanksi.** Untuk pelanggaran, bicarakan surat peringatan dengan SDM.
- **Satu rencana, satu atau dua ukuran.** Daftar panjang tidak akan dikerjakan.
- **Tiga puluh sampai sembilan puluh hari** biasanya cukup untuk melihat perubahan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Orangnya tidak setuju dengan angkanya | Datanya bisa keliru | Periksa bersama. Ia bisa mengajukan [klarifikasi](/help/MGT-L3-01) |
| Tinjauannya selalu tertunda | Tidak masuk kalender | Buat rapat berulang sejak hari pertama |
| Seluruh tim turun bersamaan | Bukan masalah satu orang | Cari penyebabnya di beban kerja dan prosesnya, bersama pimpinan |
| Penyebabnya masalah kesehatan | Butuh waktu, bukan target | Libatkan SDM, dan bahas cuti atau penyesuaian tugas |

## 7. Checklist Selesai dengan Benar

- [ ] Orangnya bisa menyebutkan sendiri apa yang harus berubah.
- [ ] Tanggal tinjauan berikutnya terisi.
- [ ] Bantuan dari atasan tertulis, bukan hanya tuntutan.
