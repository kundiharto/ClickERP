---
id: HRG-L3-04
title: "Karyawan keluar dengan pekerjaan, aset, dan akun yang beres"
summary: "Pekerjaan yang ditinggalkan dipindai dulu, dialihkan ke penerusnya, lalu akunnya berhenti sendiri sesudah hari terakhir."
primary_role: hr-ga
related_roles: [it-markom, manajer-direksi]
department: "SDM"
level: L3
category: edge_case
modules: [clickerp_hcm, clickerp_ownership]
menu_paths:
  - "Karyawan ▸ Masuk dan Keluar ▸ Keluar Kerja"
  - "Karyawan ▸ Berkas dan Aset ▸ Serah Terima Aset"
deep_links:
  - label: "Buka rencana keluar"
    url: "/odoo/action-clickerp_hcm.action_offboarding"
    required_permissions: [hr.group_hr_user]
  - label: "Buka serah terima aset"
    url: "/odoo/action-clickerp_hcm.action_handover"
    required_permissions: [hr.group_hr_user]
tags: [resign, keluar kerja, serah terima, aset, akun]
required_permissions: [hr.group_hr_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Rencana di Karyawan ▸ Masuk dan Keluar ▸ Keluar Kerja."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 7
automation_potential: none
friction_refs: []
key_buttons: ["Lanjut", "Jadwalkan Keluar", "Alihkan dan Selesaikan", "Catat Kembali"]
evidence_files:
  - addons/clickerp_hcm/models/offboarding.py
  - addons/clickerp_hcm/models/asset.py
  - addons/clickerp_hcm/models/departure.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Atasannya sebagai penerima serah terima, IT untuk aset |
| **Dipakai saat** | Karyawan mengundurkan diri, kontraknya tidak diperpanjang, atau diberhentikan |
| **Yang harus sudah ada** | Tanggal hari terakhir dan nama penerima pekerjaannya |
| **Hasil akhir** | Pekerjaannya punya pemilik baru, asetnya kembali, dan akunnya berhenti tepat waktu |

## 2. Skenario Lapangan

Seorang sales keluar. Seminggu kemudian pelanggan bertanya soal penawaran yang tidak pernah dijawab, dan laptopnya belum ada yang menagih.

Semuanya tercatat atas nama akun yang sudah mati, jadi tidak muncul di daftar kerja siapa pun.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Karyawan ▸ Masuk dan Keluar ▸ Keluar Kerja**, lalu buka satu rencana.
2. Baca daftar **Pekerjaan yang Ditinggalkan**. Yang masih harus diurus berada di atas, dan yang jumlahnya nol tampil pudar di bawahnya.

Rencana yang masih **Disiapkan** belum mengubah apa pun pada karyawannya. Jangan mengklik **Jadwalkan Keluar** dari latihan ini.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka data karyawannya, lalu klik **Proses Keluar**.
2. Isi alasan, hari terakhir, dan penerima serah terimanya. Klik **Lanjut**.
3. Periksa pekerjaan yang ditemukan. Isi **Dialihkan ke** bila penerimanya berbeda, dan klik **Biarkan** bila memang tidak perlu dipindah. Klik **Alihkan** hanya untuk yang harus berpindah hari ini.
4. Klik **Lanjut**. Periksa aset yang masih dipegang dan akun yang akan berakhir.
5. Klik **Lanjut**, tinjau semuanya, lalu klik **Jadwalkan Keluar**. Yang masih **Belum** berpindah sendiri pada hari terakhirnya.
6. Saat asetnya kembali, buka **Karyawan ▸ Berkas dan Aset ▸ Serah Terima Aset**. Isi kondisinya, lalu klik **Catat Kembali**.
7. Sesudah hari terakhir, buka lagi rencananya. Bila masih ada baris **Belum**, baca keterangannya dan pilih penerima lain.

> **Estafet ke Penerima:** ia mendapat satu tugas berisi jumlah dan yang harus didahulukan. Minta karyawan yang keluar menjelaskan yang masih berjalan sebelum hari terakhirnya.

## 5. Aturan & Guardrail di Balik Layar

- **Pekerjaan yang baru masuk ikut berpindah** pada hari terakhir, tepat sebelum akunnya ditutup. Bisa dimatikan di **Kebijakan SDM** lewat **Alihkan Sisanya pada Hari Terakhir**.
- **Penerimanya tidak dibanjiri email.** Ribuan pelanggan pun menjadi satu tugas.
- **Akhir Kerja Sama** di menu tiga titik membuka halaman yang sama, jadi tidak ada jalan yang melewati serah terima.
- **Mengarsipkan langsung pun tidak menghilangkan pekerjaan.** Kegiatan, persetujuan yang menunggu, dan bawahannya naik ke atasannya. Pelanggan dan dokumen tetap menunggu keputusan Anda, dan HR diingatkan di Insights.
- **Akun masuknya berhenti sehari sesudah hari terakhir**, walaupun asetnya belum kembali.
- **Aset yang belum kembali menahan penyelesaian**, bukan menahan penutupan akun. Manajer SDM boleh melepasnya dengan menulis alasan.
- **Pekerjaan yang jumlahnya tidak diketahui ditulis Tidak Tersedia**, bukan nol. Percakapan WhatsApp termasuk di sini dan perlu diperiksa di OmniCRM.
- **Aturannya bisa disesuaikan** di **Kebijakan SDM**, tab **Keluar Kerja**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Orangnya batal keluar | Rencananya sudah dijadwalkan | Klik **Batalkan**. Pekerjaan yang sudah dialihkan perlu dikembalikan sendiri |
| Statusnya tidak juga **Selesai** | Masih ada aset yang dipegang | Catat pengembaliannya, atau minta Manajer SDM melepasnya |
| Penerimanya juga keluar | Penerusnya salah pilih | Pada hari terakhir, sisanya otomatis ke atasannya. Yang sudah berpindah: buat rencana keluar untuk penerimanya |
| Orangnya sudah diarsipkan sebelum serah terima | Akunnya dihentikan mendadak | Buka datanya, klik **Serah Terima Susulan**, lalu **Alihkan dan Selesaikan** di langkah terakhir |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada baris pekerjaan yang masih **Belum**.
- [ ] Semua asetnya **Kembali**, atau dilepas dengan alasan.
- [ ] Gaji terakhirnya masuk pay run. Lihat [gaji terakhir karyawan yang keluar](/help/HRG-L3-02).
- [ ] Pesangon atau penggantian haknya sudah diajukan lewat **Hitung Hak Akhir**. Lihat [pesangon karyawan yang berhenti](/help/HRG-L3-03).
