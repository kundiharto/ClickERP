---
id: HRG-L1-03
title: "Menyusun dan menerbitkan jadwal shift mingguan"
summary: "Isi jadwal dalam satu layar, terbitkan sekali, dan biarkan yang kosong diambil rekan yang bisa."
primary_role: hr-ga
related_roles: [gudang, produksi]
department: "SDM"
level: L1
category: daily_ops
modules: [clickerp_planning]
menu_paths:
  - "Planning ▸ Jadwal ▸ Jadwal per Sumber Daya"
  - "Planning ▸ Jadwal ▸ Shift Terbuka"
  - "Planning ▸ Jadwal ▸ Terbitkan & Kirim"
deep_links:
  - label: "Buka jadwal mingguan"
    url: "/odoo/action-clickerp_planning.action_grid"
    required_permissions: [clickerp_planning.group_planning_user]
  - label: "Buka shift terbuka"
    url: "/odoo/action-clickerp_planning.action_slot_open"
    required_permissions: [clickerp_planning.group_planning_user]
tags: [shift, jadwal mingguan, tukar shift]
required_permissions: [clickerp_planning.group_planning_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Shift Teknisi dan Staf Umum pada minggu 21 Desember 2026."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Terbitkan & Kirim", "Saya Ambil", "Minta Tukar"]
evidence_files:
  - addons/clickerp_planning/models/planning.py
  - addons/clickerp_planning/wizard/wizard.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer SDM |
| **Dibantu oleh** | Karyawan yang dijadwalkan |
| **Dipakai saat** | Setiap akhir minggu, untuk minggu berikutnya |
| **Yang harus sudah ada** | Peran karyawan dan templat shift |
| **Hasil akhir** | Jadwal terbit, dan setiap orang tahu jam kerjanya |

## 2. Skenario Lapangan

Jadwal gudang dibagikan lewat pesan pribadi. Senin pagi ternyata dua orang datang untuk shift yang sama, sedangkan shift sore kosong karena orangnya cuti.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Planning ▸ Jadwal ▸ Jadwal per Sumber Daya**.
2. Pindah ke minggu 21 Desember 2026 dengan tombol panah di samping **Hari Ini**.
3. Baca shift setiap orang dan jumlah jamnya di kolom paling kanan.

Jangan klik **Terbitkan & Kirim** saat berlatih, karena jadwalnya dikirim lewat email.

## 4. Langkah Penyelesaian & Titik Estafet

**Manajer SDM**

1. Buka **Planning ▸ Jadwal ▸ Jadwal per Sumber Daya**, lalu pindah ke minggu depan.
2. Klik dua kali kotak pada baris orangnya dan hari yang diinginkan. Pilih **Peran** dan **Templat**; jamnya terisi sendiri.
3. Untuk hari-hari yang sama, centang **Ulangi**, pilih satuannya, dan isi **Ulangi Sampai**.
4. Belum tahu siapa yang mengisi? Kosongkan **Sumber Daya**. Shift itu menjadi shift terbuka.
5. Klik **Terbitkan & Kirim**, lalu periksa tanggal **Dari** dan **Sampai**. Bila ada shift yang jatuh pada cuti, jendelanya menyebut nama dan tanggalnya. Biarkan **Jadikan shift terbuka** tercentang supaya rekannya bisa mengambil, lalu klik **Terbitkan & Kirim** sekali lagi.
6. Ada perubahan setelah terbit? Ubah shiftnya langsung, lalu klik **Kabarkan Perubahan**. Hanya orang yang jadwalnya berubah yang mendapat email.

> **Estafet ke karyawan:** jadwalnya tiba lewat email dan tampil di kartu **Jadwal Saya**, di **Kepegawaian Saya**.

**Karyawan**

7. Buka **Kepegawaian Saya**. Di kartu **Jadwal Saya**, klik **Saya Ambil** pada shift yang sanggup diisi.

## 5. Aturan & Guardrail di Balik Layar

- **Satu orang tidak bisa memegang dua shift yang bertabrakan.** Sistem menolak dan menyebut namanya.
- **Bingkai merah di jadwal berarti bentrok dengan cuti.** Tanda lonceng berarti shiftnya berubah dan orangnya belum dikabari.
- **Pengulangan melewati tanggal yang bentrok.** Tanggalnya disebut di shift pertama, di kotak **Hasil pengulangan**.
- **Shift terbuka hanya bisa diambil orang yang memiliki perannya,** yang tidak sedang cuti, dan sebelum shiftnya dimulai. Hanya satu orang yang mendapatkannya.
- **Karyawan tidak perlu akses Planning.** Kartunya hanya menampilkan shiftnya sendiri dan yang bisa ia ambil, tanpa nama rekannya.
- **Cuti yang disetujui setelah jadwal dibuat** mengubah shift orang itu menjadi shift terbuka, supaya bisa diambil rekannya.
- **Tidak bisa hadir?** Klik **Minta Tukar** di shift sendiri. Rekan yang perannya sama dan jamnya kosong bisa mengambilnya.
- **Yang menyusun dan menerbitkan jadwal** hanya Manajer SDM dan Manajer Layanan. Staf HR bisa membacanya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| “…sudah punya shift yang bentrok pada waktu tersebut” | Orang itu sudah dijadwalkan di jam yang sama | Ubah jamnya, atau pilih orang lain |
| “Isi email kerja untuk: …” | Email kerja orang itu kosong | Isi di data karyawannya. Bila mendesak, klik **Terbitkan Saja** dan kabari orangnya langsung |
| “Anda tidak memiliki peran …” saat mengambil shift | Perannya belum terdaftar | Manajer SDM menambahkannya di **Planning ▸ Konfigurasi ▸ Peran** |
| Kartu **Jadwal Saya** tidak tampil | Belum ada shift terbit miliknya, dan tidak ada shift terbuka yang cocok | Periksa **Peran Planning** di data karyawannya, dan pastikan jadwalnya sudah terbit |
| Tombolnya **Saya Tidak Bisa Hadir**, bukan **Minta Tukar** | Perusahaan mengizinkan pelepasan shift | Klik tombol itu; shiftnya menjadi terbuka untuk rekan |
| Tanda lonceng tidak hilang setelah **Kabarkan Perubahan** | Email kerja orang itu kosong | Isi emailnya di data karyawan, lalu klik lagi. Bila mendesak, kabari langsung |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada shift pada hari cuti orangnya.
- [ ] Semua shift minggu itu berstatus **Terbit**, dan tidak ada tanda lonceng yang tersisa.
- [ ] Setiap shift terbuka sudah ada yang mengambil sebelum harinya tiba.
