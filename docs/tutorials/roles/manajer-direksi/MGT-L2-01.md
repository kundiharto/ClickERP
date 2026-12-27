---
id: MGT-L2-01
title: "Penyetuju cuti panjang: alihkan keputusan ke rekan"
summary: "Penyetuju akan cuti dua minggu. Alihkan setiap permintaan yang menunggu ke rekan setara, dengan alasan yang tercatat."
primary_role: manajer-direksi
related_roles: [purchasing, finance]
department: "Manajemen"
level: L2
category: variation
modules: [clickerp_approvals]
menu_paths:
  - "Persetujuan ▸ Manajer ▸ Persetujuan untuk Ditinjau"
deep_links:
  - label: "Buka Persetujuan untuk Ditinjau"
    url: "/odoo/action-clickerp_approvals.action_request_review"
    required_permissions: [base.group_user]
tags: [cuti, pengganti, delegasi, penyetuju, persetujuan, mendesak]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: "Persetujuan ▸ Manajer ▸ Persetujuan untuk Ditinjau. Buka satu permintaan yang menunggu dan baca daftar penyetujunya."
last_verified_at: "2026-12-27"
friction_level: moderate
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-APV-05]
key_buttons: ["Delegasikan", "Setujui", "Tolak"]
evidence_files:
  - addons/clickerp_approvals/models/request.py
  - addons/clickerp_approvals/models/category.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer atau Direktur yang akan berhalangan |
| **Dibantu oleh** | Rekan yang menggantikan, dan Administrator (membuka izinnya di kategori) |
| **Dipakai saat** | Anda akan cuti, sakit, atau bepergian tanpa bisa membuka aplikasi |
| **Yang harus sudah ada** | Kategori persetujuannya mengizinkan pengalihan |
| **Hasil akhir** | Tidak ada permintaan yang menunggu orang yang sedang tidak ada |

## 2. Skenario Lapangan

Manajer berangkat umrah dua minggu. Pada hari ketiga, pembelian suku cadang mendesak masuk dan menunggu keputusannya.

Staf Pembelian menelepon berkali-kali. Akhirnya barang dipesan tanpa persetujuan, "nanti disusulkan". Kendalinya hilang justru saat paling dibutuhkan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Persetujuan ▸ Manajer ▸ Persetujuan untuk Ditinjau**.
2. Buka satu permintaan dan baca daftar penyetujunya. Sebagian permintaan punya lebih dari satu, jadi salah satunya bisa memutuskan.
3. Periksa apakah tombol **Delegasikan** tampil. Bila tidak, kategorinya belum mengizinkan pengalihan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Seminggu sebelum berangkat, minta Administrator mencentang **Boleh Didelegasikan** pada kategori yang biasa Anda putuskan.
2. Buka **Persetujuan untuk Ditinjau** dan putuskan sendiri sebanyak mungkin. Yang dialihkan sebaiknya hanya sisanya.
3. Buka permintaan yang belum bisa Anda putuskan, lalu klik **Delegasikan**.
4. Pilih **Pengganti** yang setara dan memahami urusannya, lalu tulis **Alasan**, misalnya "Cuti 5–18 Januari".
5. Ulangi untuk permintaan lain. Pengalihan berlaku untuk satu permintaan, bukan untuk satu masa cuti.
6. Untuk permintaan yang datang selama Anda pergi, minta Administrator menambahkan rekan itu sebagai penyetuju di kategorinya, lalu melepasnya setelah Anda kembali.

> **Estafet ke rekan pengganti:** ceritakan yang sudah Anda ketahui, terutama batas harga dan pemasok yang perlu diwaspadai. Permintaannya langsung muncul di **Persetujuan untuk Ditinjau** miliknya.

> **Estafet ke Staf Pembelian dan Keuangan:** beri tahu siapa yang memutuskan selama Anda pergi, supaya tidak ada yang menunggu di tempat yang salah.

## 5. Aturan & Guardrail di Balik Layar

- **Anda melepas keputusannya.** Setelah dialihkan, Anda tidak bisa lagi menyetujui permintaan itu.
- **Nama Anda tetap tercatat.** Baris penyetuju menulis pengganti itu mewakili siapa, dan alasannya masuk ke riwayat.
- **Pengaju tidak bisa menjadi pengganti.** Orang tidak boleh menyetujui permintaannya sendiri.
- **Sistem tidak memeriksa jabatan pengganti.** Memilih orang yang berwenang adalah tanggung jawab Anda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol **Delegasikan** tidak ada | Kategorinya belum mengizinkan pengalihan, atau keputusannya bukan giliran Anda | Minta Administrator mencentang **Boleh Didelegasikan** |
| Permintaan baru tetap masuk ke Anda | Pengalihan hanya berlaku untuk satu permintaan | Tambahkan rekan Anda di kategorinya selama Anda pergi |
| Rekan yang dipilih ditolak | Ia pengajunya, atau sudah menjadi penyetuju permintaan itu | Pilih orang lain. Bila ia sudah menjadi penyetuju, ia bisa langsung memutuskan |
| Sudah terlanjur berangkat | Tidak ada yang dialihkan | Buka ClickERP dari ponsel dan alihkan dari sana |
| Salah memilih pengganti | Namanya mirip | Minta orang itu mengklik **Delegasikan** ke orang yang benar |
| Urusannya cuti karyawan, bukan pembelian | Cuti diputuskan di aplikasi Cuti | Lihat [Memutuskan pengajuan cuti sebelum hari mulainya](/help/HRG-L1-02) |

## 7. Checklist Selesai dengan Benar

- [ ] **Persetujuan untuk Ditinjau** milik Anda kosong sebelum berangkat.
- [ ] Setiap pengalihan punya alasan dan tanggal.
- [ ] Pembelian dan Keuangan tahu siapa yang memutuskan.
- [ ] Setelah kembali, penyetuju tambahan di kategorinya sudah dilepas.
