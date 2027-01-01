---
id: ITM-L3-05
title: "Lupa kata sandi, HP hilang, atau akun terasa dipakai orang lain"
summary: "Pulihkan akses dalam beberapa menit, dan putuskan akses orang lain lebih dulu bila perangkatnya hilang."
primary_role: it-markom
related_roles: [hr-ga, manajer-direksi]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [base, clickerp_login_security]
menu_paths:
  - "Pengaturan ▸ User & Perusahaan ▸ User"
  - "Pengaturan ▸ User & Perusahaan ▸ Keamanan Masuk"
deep_links:
  - label: "Buka User"
    url: "/odoo/users"
    required_permissions: [base.group_erp_manager, base.group_system]
tags: [lupa kata sandi, lupa password, hp hilang, laptop hilang, akun dibajak, 2fa, autentikator]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: null
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 7
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_roles/__manifest__.py
  - addons/clickerp_login_security/models/policy.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Administrator, segera setelah diberi tahu karyawannya |
| **Dibantu oleh** | Atasan, yang memastikan permintaannya benar dari orangnya |
| **Dipakai saat** | Pengguna tidak bisa masuk, kehilangan perangkat, atau melihat perubahan yang tidak ia lakukan |
| **Yang harus sudah ada** | Kepastian bahwa yang meminta memang pemilik akunnya |
| **Hasil akhir** | Pemiliknya bisa masuk lagi, dan perangkat lama tidak bisa dipakai |

## 2. Skenario Lapangan

Seorang sales kehilangan HP di kereta. Ia mengabari temannya, bukan IT.

Dua hari kemudian baru ada yang ingat bahwa HP itu masih masuk ke daftar pelanggan dan harga.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **User**, pilih akun percobaan, lalu buka tab **Keamanan**. Lihat **Ubah sandi**, **Copy Reset Password Link**, dan status autentikasi dua faktor.
2. Jangan mengklik apa pun pada akun rekan kerja.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Karyawan:** telepon administrator **saat itu juga** bila HP atau laptop hilang. Jangan menunggu barangnya ketemu.
2. **Administrator: pastikan orangnya.** Telepon nomor yang tercatat di data karyawan. Jangan percaya chat dari nomor baru.

**Perangkat hilang atau akun dipakai orang lain: putuskan dulu**

3. Buka **User**, pilih akunnya, lalu tab **Keamanan**. Klik **Ubah sandi** dan isi sandi sementara yang acak. Semua perangkat yang masih masuk langsung keluar.
4. Bila HP-nya juga dipakai untuk kode masuk, buka menu tiga titik, lalu pilih **Nonaktifkan autentikasi dua-faktor**. Bila kodenya wajib untuk perannya, aplikasi menuntun memasangnya lagi di HP baru saat ia masuk.

**Hanya lupa kata sandi**

5. Buka tab **Keamanan**, lalu klik **Copy Reset Password Link**. Kirim tautannya langsung ke orangnya, jangan ke grup. Orangnya membuat sandinya sendiri.

**Setelah aksesnya pulih**

6. Periksa apa yang berubah sejak perangkatnya hilang: pesanan, rekening pemasok, dan rekening gaji.
7. Putuskan juga akses di luar aplikasi ini: email kantor, OmniCRM, dan nomor WhatsApp perusahaan di HP itu.

> **Estafet ke atasan dan SDM:** laporkan kejadiannya, termasuk data apa saja yang bisa terlihat dari perangkat itu.

## 5. Aturan & Guardrail di Balik Layar

- **Mengganti sandi mengeluarkan semua perangkat.** Karena itu lakukan dulu, baru mencari HP-nya.
- **Administrator tidak bisa melihat sandi lama siapa pun.**
- **Jangan menonaktifkan akunnya hanya karena lupa sandi.** Akun yang nonaktif tidak bisa dipilih lagi sebagai penanggung jawab, dan orangnya tetap tidak bisa bekerja.
- **Kode masuk dianjurkan** untuk administrator, direktur, keuangan, dan SDM. Aturannya dipilih di **Keamanan Masuk**: diingatkan dulu, atau wajib.
- **Yang wajib memakai kode tidak bisa mematikannya sendiri.** Hanya administrator yang bisa.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Email reset tidak sampai | Pengiriman emailnya belum disetel, atau masuk spam | Pakai **Copy Reset Password Link** |
| Tautannya sudah tidak berlaku | Sudah dipakai atau terlalu lama | Buat tautan baru |
| Yang meminta mengaku pimpinan dan mendesak | Bisa jadi penipuan | Telepon langsung ke nomor lamanya. Tidak ada pengecualian untuk jabatan |
| Layar tiba-tiba minta kata sandi | Kunci layar untuk perannya menyala | Ketik kata sandinya; pekerjaan yang terbuka tidak hilang |
| Satu-satunya administrator yang lupa sandi | Tidak ada administrator kedua | Selalu punya dua orang administrator. Bila sudah terjadi, hubungi pengelola server |

## 7. Checklist Selesai dengan Benar

- [ ] Pemiliknya sudah masuk dengan sandi buatannya sendiri.
- [ ] Perangkat yang hilang tidak bisa membuka aplikasi.
- [ ] Ada dua administrator yang aktif.
