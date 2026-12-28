---
id: HRG-L2-06
title: "Penilaian kinerja serentak satu departemen"
summary: "Buat penilaian satu departemen sekaligus, konfirmasi bersama-sama, lalu pantau sampai selesai."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L2
category: variation
modules: [clickerp_appraisals]
menu_paths:
  - "Appraisal ▸ Luncurkan Kampanye"
  - "Appraisal ▸ Appraisal"
  - "Kepegawaian Saya"
deep_links:
  - label: "Luncurkan kampanye"
    url: "/odoo/action-clickerp_appraisals.action_campaign"
    required_permissions: [clickerp_appraisals.group_appraisal_user, hr.group_hr_user]
  - label: "Buka daftar appraisal"
    url: "/odoo/action-clickerp_appraisals.action_appraisal"
    required_permissions: [base.group_user]
  - label: "Buka Kepegawaian Saya"
    url: "/odoo/kepegawaian-saya"
    required_permissions: [base.group_user]
tags: [penilaian kinerja, appraisal, kampanye, umpan balik]
required_permissions: [clickerp_appraisals.group_appraisal_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Departemen Sales & Business Development dengan sembilan karyawan."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Konfirmasi", "Tandai Selesai", "Jadwalkan Rapat"]
evidence_files:
  - addons/clickerp_appraisals/wizard/wizard.py
  - addons/clickerp_appraisals/models/appraisal.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf HR |
| **Dibantu oleh** | Karyawan dan atasannya |
| **Dipakai saat** | Penilaian tengah tahun atau akhir tahun |
| **Yang harus sudah ada** | Setiap karyawan sudah punya atasan di datanya |
| **Hasil akhir** | Semua penilaian selesai dengan rating dan umpan balik dua arah |

## 2. Skenario Lapangan

Penilaian akhir tahun dimulai Desember dan baru selesai Maret. Formulirnya dibuat satu per satu, dan dua orang ternyata tidak punya penilai karena atasannya belum diisi.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Appraisal ▸ Luncurkan Kampanye**.
2. Kosongkan **Karyawan**, lalu baca kotak kuning. Isinya nama yang belum punya manajer.

Klik **Batal** bila hanya berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf HR**

1. Buka **Appraisal ▸ Luncurkan Kampanye**. Pilih karyawan departemennya di **Karyawan**.
2. Periksa **Templat Appraisal** dan **Tanggal Appraisal**. Bila **Penilai Pengganti** muncul, ada yang belum punya atasan dengan akun; pilih siapa yang menilainya.
3. Klik **Jadwalkan & Kabari**.

> **Estafet ke karyawan dan atasannya:** keduanya menerima pesan, dan atasan mendapat tugas dengan tenggat tanggal penilaian.

**Karyawan**

4. Buka penilaiannya dari **Kepegawaian Saya**. Isi **Umpan Balik Karyawan**, lalu nyalakan **Bagikan ke Penilai**.

**Atasan**

5. Isi **Umpan Balik Manajer** dan **Rating Akhir**, lalu nyalakan **Bagikan ke Karyawan**.
6. Bicarakan hasilnya dengan orangnya, lalu klik **Tandai Selesai**.

## 5. Aturan & Guardrail di Balik Layar

- **Yang menilai adalah atasan langsung.** Bila ia tidak punya akun, atasannya yang menilai, dan jendelanya menyebutkan hal itu.
- **Penilai yang ikut dinilai digantikan atasannya.** Bila tidak punya atasan, ia menilai dirinya sendiri.
- **Jadwalkan** tanpa mengabari tetap tersedia dan menyimpannya sebagai draf.
- **Isian karyawan tersembunyi dari penilai** sampai ia membagikannya sendiri.
- **Karyawan tidak bisa mengisi ratingnya sendiri.**
- **Penilaian yang selesai terkunci.** Petugas bisa membukanya lagi lewat **Buka Kembali**.
- **Karyawan kosong berarti semua orang** yang boleh dinilai pembuat kampanyenya. Pilih namanya bila hanya satu departemen.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| “Belum ada penilainya: …” | Tidak punya atasan dengan akun, dan **Penilai Pengganti** kosong | Pilih penggantinya, atau keluarkan nama itu dari **Karyawan**. Belum ada yang dibuat atau dikabari |
| Penilai melihat umpan balik karyawan kosong | Belum dibagikan | Minta karyawannya menyalakan **Bagikan ke Penilai** |
| “Hanya appraisal berstatus Draft yang bisa dikonfirmasi.” | Sebagian sudah dikonfirmasi | Abaikan. Yang masih draf tetap diproses |
| “Appraisal sudah selesai dan terkunci…” | Ada yang perlu dibetulkan setelah selesai | Klik **Buka Kembali**, betulkan, lalu selesaikan lagi |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah penilaian sama dengan jumlah karyawan departemennya.
- [ ] Setiap penilaian punya penilai dan **Rating Akhir**.
- [ ] Semuanya berstatus selesai sebelum tenggatnya.
