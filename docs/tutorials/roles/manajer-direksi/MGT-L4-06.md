---
id: MGT-L4-06
title: "Mengunci nilai kinerja bulanan supaya tidak berubah lagi"
summary: "Putuskan semua klarifikasi, kunci bulannya, dan pakai koreksi bernomor bila ada yang salah sesudahnya."
primary_role: manajer-direksi
related_roles: [hr-ga]
department: "Manajemen"
level: L4
category: control_strategy
modules: [clickerp_performance, clickerp_appraisals]
menu_paths:
  - "Kinerja ▸ Konfigurasi ▸ Periode"
  - "Kinerja ▸ Pekerjaan ▸ Klarifikasi dan Koreksi"
  - "Kinerja ▸ Pekerjaan ▸ Riwayat Hasil"
deep_links:
  - label: "Buka Periode"
    url: "/odoo/action-clickerp_performance.action_period"
    required_permissions: [clickerp_performance.group_kpi_policies, clickerp_performance.group_kpi_reviews]
  - label: "Buka Klarifikasi dan Koreksi"
    url: "/odoo/action-clickerp_performance.action_adjustment"
    required_permissions: [base.group_user]
  - label: "Buka Riwayat Hasil"
    url: "/odoo/action-clickerp_performance.action_snapshot"
    required_permissions: [base.group_user]
tags: [kinerja, kunci periode, koreksi, bonus]
required_permissions: [clickerp_performance.group_kpi_org]
visibility: management_only
status: verified
sandbox_anchor: "Bulan yang sudah berakhir di 2026 bisa dibuka di Periode dan Riwayat Hasil."
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 8
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_performance/models/adjustment.py
  - addons/clickerp_performance/models/scorecard.py
  - addons/clickerp_performance/views/kpi_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Direktur | Mengunci periode dan memutuskan koreksi |
| Manajer SDM | Membereskan penghalangnya dan memutuskan klarifikasi |
| Karyawan dan atasannya | Mengajukan klarifikasi sebelum dikunci |

**Dipakai saat** bulan sudah berakhir dan nilainya akan dipakai untuk bonus atau penilaian. **Hasil akhirnya** nilai bulan itu tetap, dan setiap perubahan sesudahnya terlihat.

## 2. Skenario Lapangan

Bonus dibahas dengan nilai 82. Saat dibayarkan, nilainya menjadi 76 karena ada koreksi yang datang belakangan. Karyawannya merasa dirugikan, dan tidak ada yang bisa menunjukkan nilai yang dulu dibahas.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kinerja ▸ Konfigurasi ▸ Periode** dan baca status setiap bulan.
2. Buka bulan yang berjalan dan coba **Kunci Periode**. Baca alasan penolakannya.
3. Buka **Kinerja ▸ Pekerjaan ▸ Riwayat Hasil** untuk melihat hasil bulan yang sudah terkunci.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Manajer SDM:** pada tanggal 1, umumkan batas waktu klarifikasi, misalnya tiga hari kerja.
2. **Karyawan:** ajukan klarifikasi untuk pekerjaan yang tidak adil dinilai. Caranya ada di [panduan pekerjaan yang dihitung terlambat](/help/MGT-L3-01).
3. **Manajer SDM:** buka **Kinerja ▸ Pekerjaan ▸ Klarifikasi dan Koreksi**. Baca alasannya, lalu klik **Setujui** atau **Tolak** sampai tidak ada yang menunggu.
4. **Manajer SDM:** buka **Kinerja ▸ Konfigurasi ▸ Periode**, lalu klik **Hitung Ulang** pada bulan itu.

> **Estafet ke Direktur:** semua klarifikasi sudah diputuskan. Sampaikan nilai yang berubah banyak dibanding bulan sebelumnya.

5. **Direktur:** klik **Kunci Periode**. Baca **Harus Dibereskan** dan **Perlu Diketahui**. Yang pertama menghalangi, yang kedua hanya pemberitahuan.
6. **Direktur:** centang **Saya sudah memeriksa hasilnya**, lalu klik **Kunci Sekarang**.
7. **Manajer SDM:** pakai nilai yang sudah terkunci untuk bonus dan penilaian.

**Bila ada kesalahan setelah dikunci**

8. **Karyawan atau atasannya:** buka hasilnya di **Riwayat Hasil**, lalu klik **Ajukan Koreksi** beserta alasannya. **Direktur** atau **Manajer SDM** yang bukan pengajunya memutuskan.

## 5. Aturan & Guardrail di Balik Layar

- **Bulan yang belum berakhir tidak bisa dikunci.**
- **Hanya Direktur dan Administrator yang mengunci.** Manajer SDM menyiapkan, tetapi tidak mengunci.
- **Klarifikasi yang belum diputuskan menghalangi penguncian.**
- **Bulan terkunci tidak bisa dihitung ulang,** dan pekerjaan di dalamnya tidak bisa dikoreksi satu per satu. Yang dikoreksi adalah hasil bulannya.
- **Pengaju tidak bisa memutuskan koreksinya sendiri.**
- **Koreksi membuat hasil baru bernomor revisi.** Hasil lama tetap terlihat di **Riwayat Hasil**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Periode belum berakhir" | Bulannya masih berjalan | Tunggu tanggal 1 bulan berikutnya |
| Tidak bisa dikunci karena koreksi | Ada klarifikasi yang menunggu keputusan | Putuskan semuanya di **Klarifikasi dan Koreksi** |
| Koreksi satu pekerjaan ditolak | Bulannya sudah terkunci | Ajukan koreksi dari **Riwayat Hasil** |
| Manajer SDM tidak bisa mengunci | Hak mengunci hanya pada Direktur | Minta Direktur setelah semuanya siap |
| Koreksi datang setelah bonus dibayar | Batas waktu klarifikasinya tidak diumumkan | Putuskan koreksinya, lalu selisih bonusnya dibayar bulan berikutnya |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada klarifikasi yang menunggu keputusan.
- [ ] Bulannya terkunci sebelum bonus dibahas.
- [ ] Nilai yang dibayar sama dengan nilai yang terkunci atau revisinya.
