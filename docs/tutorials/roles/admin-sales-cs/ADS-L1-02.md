---
id: ADS-L1-02
title: "Cek kontak ganda dan alamat sebelum membuat pelanggan baru"
summary: "Ketik namanya dulu dan lihat kontak yang mirip, supaya riwayat dan piutang satu pelanggan tidak terpecah."
primary_role: admin-sales-cs
related_roles: [sales-b2b, finance]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_partner_dedupe, clickerp_address, contacts]
menu_paths:
  - "Kontak ▸ Kontak"
deep_links:
  - label: "Buka Kontak"
    url: "/odoo/contacts"
    required_permissions: [base.group_partner_manager, base.group_user_regular]
tags: [kontak, pelanggan baru, duplikat, ganda, alamat, npwp, pic, cabang]
required_permissions: [base.group_partner_manager, base.group_user_regular]
visibility: all_internal
status: verified
sandbox_anchor: "Nama perusahaan mana pun di Kontak, ditambah kata Tbk di belakangnya."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_partner_dedupe/static/src/radar/radar.xml
  - addons/clickerp_partner_dedupe/models/res_partner.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Admin Sales, Staf Penjualan, atau Finance |
| **Dibantu oleh** | Manajer Duplikat Kontak, bila sudah terlanjur ganda |
| **Dipakai saat** | Ada pelanggan, cabang, atau PIC baru |
| **Yang harus sudah ada** | Nama perusahaannya. Lebih baik lagi dengan telepon, email, atau NPWP |
| **Hasil akhir** | Satu perusahaan tercatat sekali, dengan cabang dan PIC di bawahnya |

## 2. Skenario Lapangan

Bagian pembelian sebuah pabrik menelepon. Admin membuat kontak baru dengan namanya, padahal pabrik itu sudah menjadi pelanggan tiga tahun dengan ejaan yang sedikit berbeda.

Kini ada dua pelanggan. Tunggakannya tercatat di kontak lama, sedangkan pesanan barunya masuk ke kontak baru yang terlihat bersih.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kontak** dan salin nama satu perusahaan.
2. Klik **Baru**, ketik nama itu ditambah "Tbk", lalu tekan Tab.

Panel **Duplicate Radar** muncul di atas formulir. Klik **Pakai data yang ada** untuk mengakhiri latihan. Tidak ada kontak yang tersimpan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Di **Kontak**, klik **Baru**. Ketik nama perusahaannya, lalu tekan Tab.
2. Bila **Duplicate Radar** muncul, baca tandanya. **Sangat mirip** hampir pasti orang yang sama; **Mungkin sama** perlu dibandingkan teleponnya.
3. Pilih salah satu. **Pakai data yang ada** membuka kontak lamanya. **Tambah sebagai Cabang/PIC di bawahnya** untuk cabang atau orang baru di perusahaan itu.
4. Bila memang perusahaan lain, klik **Tetap buat baru**, pilih alasannya, lalu **Simpan alasan**.
5. Klik **Tempel alamat**, tempel alamat dari pesan pelanggan, klik **Urai**, periksa hasilnya, lalu **Terapkan yang dicentang**. Simpan.

> **Estafet ke Finance:** NPWP yang Anda isi dipakai di faktur pajak. Bila pelanggan belum mengirimnya, tulis di catatan supaya Finance menanyakannya sebelum menagih.

## 5. Aturan & Guardrail di Balik Layar

- **Kontak yang mirip tidak bisa disimpan tanpa alasan.** Alasannya tercatat di riwayat kontak.
- **Rekan satu perusahaan tidak dianggap ganda** hanya karena alamat atau telepon kantornya sama. Nama yang mirip dengan ponsel atau email pribadi yang sama tetap ditandai.
- **NPWP yang sama selalu ditolak**, kecuali cabang dengan NITKU berbeda di bawah induk yang sama. NITKU cukup diketik 6 digit terakhirnya, dan dipakai di e-Faktur untuk faktur atas nama cabang itu.
- **NPWP dan rekening yang sudah tersimpan tampil sebagai `••••1234`** bagi yang tidak memerlukannya. Nomor aslinya tetap dipakai di faktur. Untuk menggantinya, hapus lalu ketik nomor lengkapnya.
- **Alamat hasil tempel belum mengubah apa pun** sampai **Terapkan yang dicentang** diklik. Bagian yang sudah terisi ditampilkan berdampingan dengan yang baru.
- **Nomor kedua tidak perlu kontak kedua.** Isi **Nomor WhatsApp**, atau catat di tab **Nomor & Email Lain**. Semuanya ikut dikenali saat ada yang mengetik nomor itu.
- **Mengganti telepon atau email kontak lama juga diperiksa.** Nomor milik perusahaan lain akan ditolak.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Kontak mirip sudah ada (…)" saat menyimpan | Panel Duplicate Radar belum dijawab | Klik **Tutup**, lalu pilih salah satu tombol di panel itu |
| Ada beberapa nama yang mirip dan Anda ragu | Panelnya belum menampilkan kota | Buka daftar Kontak di tab lain dan bandingkan kota serta teleponnya |
| "NPWP … sudah dipakai kontak aktif" | Perusahaannya sudah terdaftar | Pakai kontak itu. Untuk cabang, isi NITKU-nya |
| Kelurahan atau kota salah terbaca | Alamat yang ditempel tidak lengkap | Hilangkan centangnya, lalu isi sendiri |
| Kontaknya sudah terlanjur ganda | Dibuat sebelum pemeriksaan ini ada | Laporkan ke Manajer Duplikat Kontak untuk digabungkan |

## 7. Checklist Selesai dengan Benar

- [ ] Mencari nama perusahaannya di Kontak hanya menampilkan satu perusahaan.
- [ ] Orang yang menghubungi Anda tercatat di bawah perusahaannya.
- [ ] Alamatnya punya kota dan provinsi.
