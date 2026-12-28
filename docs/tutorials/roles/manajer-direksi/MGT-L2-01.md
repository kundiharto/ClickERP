---
id: MGT-L2-01
title: "Penyetuju cuti panjang: alihkan keputusan ke rekan"
summary: "Penyetuju akan cuti dua minggu. Tunjuk satu pengganti untuk seluruh masa cutinya, dan keputusannya kembali sendiri sesudahnya."
primary_role: manajer-direksi
related_roles: [purchasing, finance]
department: "Manajemen"
level: L2
category: variation
modules: [clickerp_approvals]
menu_paths:
  - "Persetujuan ▸ Persetujuan Saya ▸ Pengganti Penyetuju"
  - "Persetujuan ▸ Manajer ▸ Persetujuan untuk Ditinjau"
deep_links:
  - label: "Tunjuk Pengganti Penyetuju"
    url: "/odoo/action-clickerp_approvals.action_delegation"
    required_permissions: [base.group_user]
  - label: "Buka Persetujuan untuk Ditinjau"
    url: "/odoo/action-clickerp_approvals.action_request_review"
    required_permissions: [base.group_user]
tags: [cuti, pengganti, delegasi, penyetuju, persetujuan, mendesak]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: "Persetujuan ▸ Persetujuan Saya ▸ Pengganti Penyetuju. Buka formulirnya, lalu tutup tanpa menyimpan."
last_verified_at: "2026-12-28"
friction_level: moderate
current_step_count: 5
automation_potential: partial
friction_refs: [FRIC-APV-05]
key_buttons: ["Delegasikan", "Setujui", "Tolak"]
evidence_files:
  - addons/clickerp_approvals/models/request.py
  - addons/clickerp_approvals/models/category.py
  - addons/clickerp_approvals/models/delegation.py
  - addons/clickerp_hcm_time/models/leave.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer atau Direktur yang akan berhalangan |
| **Dibantu oleh** | Rekan yang menggantikan |
| **Dipakai saat** | Anda akan cuti, sakit, atau bepergian tanpa bisa membuka aplikasi |
| **Yang harus sudah ada** | Nama rekan yang setara dan tanggal Anda pergi |
| **Hasil akhir** | Tidak ada permintaan yang menunggu orang yang sedang tidak ada |

## 2. Skenario Lapangan

Manajer berangkat umrah dua minggu. Pada hari ketiga, pembelian suku cadang mendesak masuk dan menunggu keputusannya.

Staf Pembelian menelepon berkali-kali. Akhirnya barang dipesan tanpa persetujuan, "nanti disusulkan". Kendalinya hilang justru saat paling dibutuhkan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Persetujuan ▸ Persetujuan Saya ▸ Pengganti Penyetuju**.
2. Klik **Baru** dan lihat isiannya: **Pengganti**, **Berlaku**, dan **Alasan**.
3. Tutup tanpa menyimpan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Persetujuan untuk Ditinjau** dan putuskan sendiri sebanyak mungkin sebelum berangkat.
2. **Bila Anda mengajukan cuti:** pilih rekan setara di **Pengganti Persetujuan** pada formulir cutinya. Bila dikosongkan, atasan Anda yang menggantikan. Penggantian mulai sendiri setelah cutinya disetujui.
3. **Bila pergi tanpa pengajuan cuti,** misalnya dinas luar: buka **Pengganti Penyetuju**, klik **Baru**, pilih **Pengganti**, isi tanggal **Berlaku** dan **Alasan**, lalu simpan.
4. Untuk satu permintaan saja, buka permintaannya lalu klik **Delegasikan**. Tombolnya hanya ada pada kategori yang mengizinkan.
5. Pulang lebih cepat? Buka penggantiannya, lalu klik **Batalkan**.

> **Estafet ke rekan pengganti:** ceritakan yang sudah Anda ketahui, terutama batas harga dan pemasok yang perlu diwaspadai. Selama masa itu, permintaannya muncul di **Persetujuan untuk Ditinjau** miliknya.

> **Estafet ke Staf Pembelian dan Keuangan:** beri tahu siapa yang memutuskan selama Anda pergi, supaya tidak ada yang menunggu di tempat yang salah.

## 5. Aturan & Guardrail di Balik Layar

- **Berlaku untuk seluruh masanya.** Permintaan yang sudah menunggu dan yang baru datang diteruskan ke pengganti, lalu kembali ke Anda setelah tanggalnya lewat.
- **Pengganti tidak mendapat hak akses tambahan.** Ia hanya memutuskan permintaan yang seharusnya menunggu Anda.
- **Kategori tertentu bisa tetap menunggu orangnya.** Administrator mematikan **Diganti Saat Berhalangan** di kategorinya.
- **Nama Anda tetap tercatat.** Baris penyetuju menulis pengganti itu mewakili siapa, dan alasannya masuk ke riwayat.
- **Pengaju tidak bisa menjadi pengganti.** Orang tidak boleh menyetujui permintaannya sendiri.
- **Sistem tidak memeriksa jabatan pengganti.** Memilih orang yang berwenang adalah tanggung jawab Anda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Permintaan tetap menunggu Anda | Cutinya belum disetujui, tanggalnya belum mulai, atau kategorinya harus menunggu orangnya | Periksa statusnya di **Pengganti Penyetuju** |
| Cuti disetujui, tetapi penggantinya tidak terpasang | Orang yang dipilih tidak punya akses, atau ia sendiri sedang digantikan | Baca alasannya di riwayat pengajuan cuti, lalu buat sendiri di **Pengganti Penyetuju** |
| Rekan yang dipilih ditolak | Ia pengajunya, atau sudah menjadi penyetuju permintaan itu | Pilih orang lain. Bila ia sudah menjadi penyetuju, ia bisa langsung memutuskan |
| Sudah terlanjur berangkat | Belum menunjuk pengganti | Buka **Pengganti Penyetuju** dari ponsel. Manajer Persetujuan juga bisa mengisinya untuk Anda |
| Salah memilih pengganti | Namanya mirip | Klik **Batalkan** di penggantian itu, lalu buat yang benar |
| Urusannya cuti karyawan, bukan pembelian | Cuti diputuskan di aplikasi Cuti | Lihat [Memutuskan pengajuan cuti sebelum hari mulainya](/help/HRG-L1-02) |

## 7. Checklist Selesai dengan Benar

- [ ] **Persetujuan untuk Ditinjau** milik Anda kosong sebelum berangkat.
- [ ] Penggantiannya berstatus **Terjadwal** atau **Berlaku** dengan tanggal yang benar.
- [ ] Pembelian dan Keuangan tahu siapa yang memutuskan.
- [ ] Setelah kembali, penggantiannya berstatus **Selesai**.
