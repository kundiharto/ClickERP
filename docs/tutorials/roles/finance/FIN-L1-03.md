---
id: FIN-L1-03
title: "Foto struk perjalanan dan ajukan penggantian biaya"
summary: "Unggah foto struk begitu diterima, lengkapi empat isian, lalu ajukan ke atasan tanpa menunggu akhir bulan."
primary_role: finance
related_roles: [hr-ga, manajer-direksi]
department: "Keuangan"
level: L1
category: daily_ops
modules: [hr_expense, clickerp_expense_ai]
menu_paths:
  - "Pengeluaran ▸ Pengeluaran Saya ▸ Pengeluaran Saya"
  - "Pengeluaran ▸ Pengeluaran Saya ▸ Pengeluaran untuk Diproses"
deep_links:
  - label: "Buka Pengeluaran Saya"
    url: "/odoo/expenses"
    required_permissions: [base.group_user]
  - label: "Buka Pengeluaran untuk Diproses"
    url: "/odoo/expenses-to-process"
    required_permissions: [base.group_user]
tags: [struk, reimbursement, penggantian, biaya, perjalanan, bensin, hotel]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: "Foto struk apa pun milik Anda. Simpan sebagai draf, lalu hapus."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 5
automation_potential: full_with_permission
friction_refs: []
key_buttons: ["Ajukan", "Reset"]
evidence_files:
  - addons/clickerp_expense_ai/models/hr_expense.py
  - addons/clickerp_expense_ai/views/expense_views.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Karyawan yang mengeluarkan uang |
| **Dibantu oleh** | Atasan yang menyetujui, lalu Finance yang mengganti |
| **Dipakai saat** | Ada pengeluaran untuk pekerjaan, sebaiknya di hari yang sama |
| **Yang harus sudah ada** | Foto struk yang terbaca |
| **Hasil akhir** | Pengeluaran berstatus **Diajukan** dan menunggu keputusan atasan |

## 2. Skenario Lapangan

Teknisi pulang dari kunjungan seminggu dengan dompet penuh struk. Diketiknya baru akhir bulan, saat tulisan di struk tol sudah pudar.

Dua struk hilang dan uangnya tidak diganti. Finance pun baru tahu ada biaya perjalanan setelah bulannya ditutup.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pengeluaran**, lalu klik **Unggah** dan pilih satu foto struk.
2. Buka drafnya dan isi, tetapi jangan klik **Ajukan**.
3. Hapus drafnya setelah selesai.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Pengeluaran ▸ Pengeluaran Saya**, lalu klik **Unggah**. Beberapa foto boleh dipilih sekaligus; setiap foto menjadi satu draf.
2. Buka drafnya. Isi **Deskripsi**, misalnya "Bensin kunjungan servis", lalu periksa kategorinya. Isinya mengikuti pengeluaran terakhir Anda.
3. Isi **Total** sesuai struk. Tanggalnya sudah diambil dari foto; betulkan bila berbeda.
4. Periksa **Dibayar oleh**: **Karyawan** bila memakai uang Anda sendiri, atau **Kartu Perusahaan** bila memakai kartu perusahaan.
5. Klik **Ajukan**. Nama atasan yang akan memutuskan tampil di dokumennya.

> **Estafet ke Atasan, lalu Finance:** atasan menemukannya di **Pengeluaran untuk Diproses**. Setelah disetujui, Finance mengganti uangnya. Anda bisa memantaunya di angka **Menunggu Reimbursement** di atas daftar.

## 5. Aturan & Guardrail di Balik Layar

- **Foto struk ikut tersimpan di pengeluarannya**, jadi Finance tidak perlu memintanya lagi.
- **Deskripsi, kategori, dan total wajib diisi** sebelum bisa diajukan.
- **Dibayar oleh menentukan siapa yang menerima uang.** Bila salah pilih, Anda bisa tidak menerima penggantian.
- **Kotak biru menyebut isian yang terisi sendiri.** Yang Anda ketik tidak ditimpa.
- **Totalnya diketik sendiri.** Pembacaan struk otomatis hanya ada bila administrator menyalakannya, dan hasilnya tetap harus diperiksa.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Masukkan deskripsi dan pilih produk untuk melanjutkan" | Deskripsi atau kategori masih kosong | Lengkapi, lalu klik **Ajukan** lagi |
| Jumlahnya salah, tetapi sudah diajukan | Terlanjur diklik | Klik **Reset**, perbaiki, lalu ajukan lagi |
| Satu struk berisi dua jenis biaya | Misalnya hotel beserta makannya | Klik **Pisahkan** |
| Struknya hilang | Tidak langsung difoto | Tanyakan Finance bukti pengganti yang diterima sebelum mengajukan |
| Tanggalnya hari ini, bukan tanggal struk | Foto dari aplikasi pesan sudah kehilangan tanggalnya | Isi tanggalnya sendiri, atau foto langsung dari kamera |
| Lama tidak diputuskan | Atasan belum membukanya | Lihat nama atasan di dokumennya, lalu ingatkan |

## 7. Checklist Selesai dengan Benar

- [ ] Statusnya **Diajukan**, bukan masih draf.
- [ ] Fotonya terbaca: tanggal, tempat, dan jumlah.
- [ ] **Dibayar oleh** sesuai dengan uang yang dipakai.
