---
id: ITM-L3-03
title: "Mencabut akses karyawan pada hari terakhirnya"
summary: "Tutup semua pintu masuk karyawan yang keluar: akun, sesi, aplikasi AI, dan otomasi, tanpa mengganggu serah terimanya."
primary_role: it-markom
related_roles: [hr-ga, manajer-direksi]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [hr, clickerp_mcp, clickerp_studio]
menu_paths:
  - "Pengaturan ▸ User & Perusahaan ▸ User"
  - "AI ▸ Aplikasi Tersambung"
  - "Studio ▸ Otomasi"
deep_links:
  - label: "Buka daftar pengguna"
    url: "/odoo/users"
    required_permissions: [base.group_erp_manager, base.group_system]
  - label: "Buka Aplikasi Tersambung"
    url: "/odoo/action-clickerp_mcp.action_connection"
    required_permissions: [base.group_system, clickerp_mcp.group_mcp_user]
tags: [karyawan keluar, akses, akun, aplikasi ai, otomasi]
required_permissions: [base.group_system]
visibility: admin_only
status: verified
sandbox_anchor: "Buat satu akun latihan. Jangan mencoba langkah ini pada akun yang sedang dipakai."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Cabut Akses"]
evidence_files:
  - addons/clickerp_mcp/models/connection.py
  - addons/clickerp_studio/models/studio_automation.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Administrator |
| **Diminta oleh** | Staf HR, setelah serah terimanya selesai |
| **Dipakai saat** | Hari terakhir seorang karyawan, atau saat aksesnya harus dihentikan segera |
| **Yang harus sudah ada** | Konfirmasi dari manajernya bahwa dokumennya sudah berpindah |
| **Hasil akhir** | Tidak ada jalan masuk yang tersisa atas nama orang itu |

## 2. Skenario Lapangan

Seorang karyawan keluar hari Jumat. Akunnya dimatikan, dan semua orang merasa selesai.

Sebulan kemudian ada yang bertanya mengapa laporan mingguan berhenti datang. Laporan itu ternyata otomasi milik orang tersebut. Aplikasi AI di laptop pribadinya juga masih tercatat tersambung.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buat akun latihan dengan satu peran.
2. Masuk dengan akun itu, lalu buat satu otomasi sederhana.
3. Arsipkan akunnya sebagai Administrator, lalu periksa apa yang terjadi pada otomasinya setelah jadwalnya tiba.

## 4. Langkah Penyelesaian & Titik Estafet

1. Pastikan HR sudah membuat **Proses Keluar** untuknya, supaya pekerjaannya punya penerima. Urutannya ada di [sales resign](/help/E2E-L3-06).
2. Buka **Studio ▸ Otomasi**, lalu cari nama pemiliknya. Catat isi otomasi yang masih dibutuhkan.

> **Estafet ke penggantinya:** otomasi tidak bisa dipindahkan. Penggantinya membuat ulang dengan akunnya sendiri, selagi pemilik lamanya masih bisa ditanya.

3. Buka **AI ▸ Aplikasi Tersambung**. Klik **Cabut Akses** di setiap koneksi miliknya.
4. Buka daftar pengguna dan periksa akunnya. Bila hari terakhirnya di **Proses Keluar** sudah lewat, akunnya sudah nonaktif. Bila belum, arsipkan dari menu tiga titik.
5. Tampilkan pengguna yang diarsipkan dan pastikan namanya ada di sana.
6. Cabut akses di luar aplikasi ini: email kantor, penyimpanan berkas, WhatsApp, dan perangkat yang dipinjamkan.

> **Estafet ke HR dan manajernya:** kirim daftar yang sudah dicabut beserta jamnya.

## 5. Aturan & Guardrail di Balik Layar

- **Akun yang diarsipkan tidak bisa masuk lagi.** Riwayat pekerjaannya tetap ada atas namanya.
- **Kegiatan dan persetujuan yang menunggunya naik ke atasannya** saat akunnya dimatikan, menurut data karyawan. Pelanggan dan dokumennya tidak ikut; penerimanya dipilih HR.
- **Aplikasi AI ikut tertolak begitu akunnya nonaktif**, karena haknya diperiksa setiap kali dipakai. Koneksinya masih tertulis aktif di daftar sampai dicabut.
- **Otomasi milik akun nonaktif dijeda sendiri** pada jadwal berikutnya. Alasannya tertulis di riwayat otomasi itu.
- **Hanya pemilik yang bisa menjeda atau mengaktifkan lagi otomasinya.** Administrator hanya bisa melihat.
- **Mengarsipkan lebih aman daripada menghapus.** Menghapus akun memutus jejak siapa mengerjakan apa.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Aksesnya harus dihentikan saat itu juga | Tidak ada waktu serah terima | Arsipkan akunnya lebih dulu, lalu minta HR menyerahkan pekerjaannya lewat **Proses Keluar** atau **Serah Terima Susulan** |
| Laporan otomatis berhenti | Pemilik otomasinya sudah nonaktif | Buat ulang dengan akun yang aktif |
| Permintaan baru ditolak dengan pesan penyetujunya sudah tidak aktif | Orangnya tidak punya atasan yang bisa menggantikan | Ganti penyetujunya di kategori persetujuan, lalu minta pengajunya mengirim lagi |
| Orangnya kembali bekerja | Akunnya diarsipkan | Aktifkan lagi akunnya dan periksa perannya. Aplikasi AI harus disambungkan ulang |

## 7. Checklist Selesai dengan Benar

- [ ] Akunnya berada di daftar yang diarsipkan.
- [ ] Tidak ada koneksi aplikasi AI yang masih aktif atas namanya.
- [ ] Otomasi yang masih dibutuhkan sudah berjalan atas nama orang lain.
