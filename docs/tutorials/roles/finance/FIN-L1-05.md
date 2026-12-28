---
id: FIN-L1-05
title: "Setor dan lapor PPh yang dipotong setiap bulan"
summary: "Kumpulkan semua PPh yang dipotong bulan lalu, terbitkan buktinya, lalu siapkan rekap untuk setor dan lapor."
primary_role: finance
related_roles: [hr-ga, purchasing]
department: "Keuangan"
level: L1
category: daily_ops
modules: [clickerp_l10n_id_tax]
menu_paths:
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Bukti Potong PPh"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Laporan PPh"
deep_links:
  - label: "Buka Bukti Potong PPh"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_withholding"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
  - label: "Buka Laporan PPh"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_report_wizard"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
tags: [pph 23, pph 4 ayat 2, setor pajak, lapor spt masa, bukti potong, rekap pph]
required_permissions: [clickerp_l10n_id_tax.group_tax_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Bukti potong PPh bulan lalu, baik yang draf maupun yang sudah terbit."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: ["Terbitkan", "Cetak PDF", "Impor Nomor dari Coretax"]
evidence_files:
  - addons/clickerp_l10n_id_tax/wizard/report_wizard.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan yang memegang pajak |
| **Dibantu oleh** | Staf SDM, untuk PPh 21 karyawan |
| **Dipakai saat** | Awal bulan, untuk pemotongan bulan sebelumnya |
| **Yang harus sudah ada** | Tagihan jasa dan sewa yang sudah dipotong PPh dan diposting |
| **Hasil akhir** | Rekap per jenis pajak yang siap disetor dan dilaporkan |

## 2. Skenario Lapangan

Bulan lalu ada tujuh tagihan jasa yang dipotong PPh. Dua di antaranya masih draf, dan satu dibuat di hari terakhir.

Yang disetor hanya lima. Dua pemasok menanyakan bukti potongnya, dan dendanya baru datang beberapa bulan kemudian.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Bukti Potong PPh**, lalu saring yang masih draf.
2. Buka **Laporan PPh**, isi **Dari** dan **Sampai** dengan bulan lalu, dan cetak **Rekap PPh per Jenis**. Mencetak tidak mengubah data apa pun.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Bukti Potong PPh** dan saring bulan lalu. Buka tiap yang masih draf, periksa pemasok, NPWP, dan objek pajaknya, lalu klik **Terbitkan**.
2. Buka **Laporan PPh**, isi **Dari** dan **Sampai**, lalu ambil **Rekap PPh per Jenis** dan **Daftar Bukti Potong**. Nyalakan **Sertakan Draf** sekali saja untuk memastikan tidak ada yang tertinggal.
3. Cocokkan totalnya dengan saldo utang PPh di pembukuan, lalu buat kode billing dan setor.
4. Laporkan di Coretax. Data mentahnya bisa diambil dengan **Ekspor XLSX** atau **Ekspor CSV** dari laporan yang sama.
5. Setelah nomor resminya terbit, isi lewat **Impor Nomor dari Coretax**, lalu kirim **Cetak PDF** ke tiap pemasok.

> **Estafet ke SDM:** PPh 21 karyawan dihitung di Payroll dan tidak masuk laporan ini. Minta angkanya di hari yang sama supaya disetor bersama.

## 5. Aturan & Guardrail di Balik Layar

- **Bukti potong lahir dari tagihannya.** Cara memotongnya ada di [bayar jasa dan potong PPh 23](/help/FIN-L2-02).
- **Yang masih draf tidak ikut dihitung** kecuali Anda memintanya.
- **Batas setor dan lapor tidak dijaga aplikasi.** Umumnya setor tanggal 15 dan lapor tanggal 20 bulan berikutnya. Pastikan ke konsultan pajak Anda, karena aturannya bisa berubah.
- **Nomor dari aplikasi bukan nomor resmi.** Yang sah untuk pemasok adalah nomor dari Coretax.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Totalnya beda dengan pembukuan | Ada bukti potong yang masih draf, atau jurnal yang dibuat manual | Cetak ulang dengan **Sertakan Draf**, lalu bandingkan barisnya |
| Tagihan bulan lalu baru datang sekarang | Pemasok terlambat mengirim | Tanyakan ke konsultan pajak, masuk masa mana. Jangan memundurkan tanggalnya sendiri |
| Pemasok tidak punya NPWP | Tarifnya bisa berbeda | Tanyakan dulu, lalu pilih objek pajak yang sesuai sebelum diterbitkan |
| Bukti potong terlanjur terbit dan salah | Objek pajak atau nilainya keliru | Klik **Batalkan**, lalu betulkan dari tagihannya |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada bukti potong bulan lalu yang masih draf.
- [ ] Jumlah yang disetor sama dengan rekapnya.
- [ ] Bukti setor dan bukti lapor tersimpan di folder bulannya.
