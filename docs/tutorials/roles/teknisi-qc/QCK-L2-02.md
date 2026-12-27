---
id: QCK-L2-02
title: "Proyek instalasi di lokasi pelanggan dari survei sampai serah terima"
summary: "Satu proyek berisi semua tugas lintas bagian, dengan tenggat dan penanggung jawab yang jelas."
primary_role: teknisi-qc
related_roles: [sales-proyek, gudang, finance]
department: "Teknik & Layanan"
level: L2
category: variation
modules: [project, clickerp_field_service]
menu_paths:
  - "Proyek ▸ Project"
  - "Layanan Lapangan ▸ Tugas"
deep_links:
  - label: "Buka Proyek"
    url: "/odoo/project"
    required_permissions: [project.group_project_manager, project.group_project_user]
  - label: "Buka Tugas Lapangan"
    url: "/odoo/action-clickerp_field_service.action_fsm_task"
    required_permissions: [project.group_project_user]
tags: [instalasi, proyek, pemasangan, commissioning, berita acara, serah terima, pelatihan]
required_permissions: [project.group_project_manager]
visibility: role_restricted
status: verified
sandbox_anchor: "Proyek yang sudah punya tugas dan tanggal rencana."
last_verified_at: "2026-12-28"
friction_level: moderate
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-PRJ-01]
key_buttons: ["Mulai Timer", "Tandai Selesai"]
evidence_files:
  - addons/clickerp_field_service/models/task.py
  - docs/kelola-kerja/README.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer Layanan |
| **Dibantu oleh** | Penjualan, Gudang, dan Keuangan sesuai tugasnya |
| **Dipakai saat** | Pesanan memuat pemasangan, uji coba, atau pelatihan di lokasi pelanggan |
| **Yang harus sudah ada** | Pesanan yang sudah dikonfirmasi, dan narahubung di lokasi |
| **Hasil akhir** | Alat terpasang, berita acara ditandatangani, dan tagihan akhirnya bisa keluar |

## 2. Skenario Lapangan

Alat besar dikirim ke pabrik pelanggan. Teknisinya datang, dan ternyata stopkontaknya tidak sesuai.

Kunjungannya diulang minggu depan. Berita acaranya baru diminta sebulan kemudian, dan tagihan pelunasannya ikut tertahan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Proyek** dan masuk ke salah satu yang punya tugas. Perhatikan tahapnya: Baru, Dalam Proses, Selesai.
2. Buka satu tugas dan lihat penanggung jawab dan tenggatnya. Cukup dibaca.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Proyek ▸ Baru**. Beri nama yang memuat **nomor pesanan dan nama pelanggan**, isi tanggal rencananya, lalu klik **Buat project**.
2. Buat tugasnya, masing-masing dengan satu penanggung jawab dan tenggat:
   - Survei lokasi: listrik, air, meja, dan akses masuk
   - Siapkan dan kirim barang
   - Pasang dan uji coba
   - Pelatihan pengguna
   - Berita acara serah terima

> **Estafet ke Penjualan, Gudang, dan Keuangan:** tugasnya boleh diberikan ke bagian lain. Yang ditugasi menemukannya di **Pekerjaan Saya**.

3. **Jangan mengirim barang sebelum survei selesai.** Tulis hasil surveinya di tugasnya, lengkap dengan foto.
4. Untuk hari kunjungan, buat **Tugas Lapangan** untuk teknisinya. Di sana ada timer, material, lembar kerja, dan tanda tangan pelanggan.
5. Di lokasi, teknisi mengklik **Mulai Timer**, mengisi lembar kerja, meminta tanda tangan, lalu mengklik **Tandai Selesai**.
6. Unggah berita acara yang ditandatangani ke tugas terakhirnya.
7. Kabari Keuangan untuk menagih pelunasannya, lalu tandai semua tugas selesai.

## 5. Aturan & Guardrail di Balik Layar

- **Hanya Manajer Layanan dan administrator yang bisa membuat proyek.** Yang lain bisa membuat dan mengerjakan tugas di dalamnya.
- **Proyek tidak tersambung otomatis ke pesanan.** Karena itu nomor pesanannya wajib ada di nama proyek.
- **Tugas lapangan memakai layar tersendiri** supaya jam dan materialnya bisa ditagih. Langkah lengkapnya ada di [mengirim teknisi ke lokasi](/help/ADS-L2-03).

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Lokasinya belum siap | Listrik atau ruangannya belum ada | Geser tenggat semua tugas setelahnya, lalu kabari Penjualan hari itu juga |
| Pelanggan menunda serah terima | Masih ada yang dikeluhkan | Tulis keluhannya sebagai tugas baru. Jangan menandai proyeknya selesai |
| Tugasnya tidak ada yang mengerjakan | Penanggung jawabnya kosong | Setiap tugas wajib punya satu nama |
| Proyeknya mirip dengan yang lalu | Tugasnya diketik ulang | Gandakan proyek lama, lalu ganti nama dan tanggalnya |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap tugas punya satu penanggung jawab dan tenggat.
- [ ] Berita acara yang ditandatangani terunggah.
- [ ] Keuangan sudah dikabari untuk menagih pelunasan.
