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
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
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

1. Buka **Proyek**, klik **Dari Templat**, lalu pilih **Instalasi Alat**. Ketik **Nomor Pesanan**; nama, pelanggan, dan tenggatnya terisi sendiri. Klik **Buat project**. Bila Anda bisa membuka pesanannya, cukup klik **Buat Proyek Instalasi** di sana.
2. Kelima tugasnya sudah ada: survei, kirim, pasang dan uji coba, pelatihan, dan berita acara. Isi satu penanggung jawab dan tenggat di tiap tugas.

> **Estafet ke Penjualan, Gudang, dan Keuangan:** tugasnya boleh diberikan ke bagian lain. Yang ditugasi menemukannya di **Pekerjaan Saya**.

3. **Jangan mengirim barang sebelum survei selesai.** Tulis hasil surveinya di tugasnya, lengkap dengan foto.
4. Untuk hari kunjungan, buat **Tugas Lapangan** untuk teknisinya. Di sana ada timer, material, lembar kerja, dan tanda tangan pelanggan.
5. Di lokasi, teknisi mengklik **Mulai Timer**, mengisi lembar kerja, meminta tanda tangan, lalu mengklik **Tandai Selesai**.
6. Unggah berita acara yang ditandatangani ke tugas berita acaranya. Keuangan langsung mendapat tugas menagih pelunasan. Lalu tandai semua tugas selesai.

## 5. Aturan & Guardrail di Balik Layar

- **Hanya Manajer Layanan dan administrator yang bisa membuat proyek.** Yang lain bisa membuat dan mengerjakan tugas di dalamnya.
- **Satu pesanan hanya punya satu proyek instalasi.** Setelah dibuat, tombol **Proyek** muncul di pesanannya, juga untuk sales.
- **Berkas pertama di tugas berita acara dianggap berita acaranya.** Isinya tidak diperiksa, jadi unggah yang benar. Kabar ke Keuangan hanya dikirim sekali.
- **Tugas dan nama di templat bisa diubah** di Konfigurasi proyek. Penerima kabarnya dipilih di **Pengaturan ▸ Proyek**.
- **Proyek tanpa pesanan** tetap dibuat lewat **Baru**.
- **Tugas lapangan memakai layar tersendiri** supaya jam dan materialnya bisa ditagih. Langkah lengkapnya ada di [mengirim teknisi ke lokasi](/help/ADS-L2-03).

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Lokasinya belum siap | Listrik atau ruangannya belum ada | Geser tenggat semua tugas setelahnya, lalu kabari Penjualan hari itu juga |
| Pelanggan menunda serah terima | Masih ada yang dikeluhkan | Tulis keluhannya sebagai tugas baru. Jangan menandai proyeknya selesai |
| Tugasnya tidak ada yang mengerjakan | Penanggung jawabnya kosong | Setiap tugas wajib punya satu nama |
| “Tidak ada pesanan … yang sudah dikonfirmasi” | Nomornya keliru, atau pesanannya belum dikonfirmasi | Periksa nomornya, atau tanyakan ke Penjualan |
| Tugasnya selalu ada yang kurang | Templatnya belum cocok dengan cara kerja Anda | Tambahkan tugasnya di templat **Instalasi Alat**, bukan di tiap proyek |
| Pesanannya dibatalkan | Proyeknya tidak ikut batal | Arsipkan proyeknya sendiri |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap tugas punya satu penanggung jawab dan tenggat.
- [ ] Berita acara yang ditandatangani terunggah.
- [ ] Keuangan sudah mendapat tugas menagih pelunasan.
