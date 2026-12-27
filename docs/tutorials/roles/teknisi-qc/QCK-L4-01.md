---
id: QCK-L4-01
title: "Jadwalkan kalibrasi ulang alat standar milik sendiri"
summary: "Buat jadwal kalibrasi yang berulang sendiri dan pisahkan alat standar yang sudah lewat jadwal."
primary_role: teknisi-qc
related_roles: [produksi, gudang]
department: "Teknik & Layanan"
level: L4
category: control_strategy
modules: [maintenance]
menu_paths:
  - "Maintenance ▸ Peralatan"
  - "Maintenance ▸ Maintenance ▸ Permintaan Maintenance"
deep_links:
  - label: "Buka Peralatan"
    url: "/odoo/equipments"
    required_permissions: [base.group_user, maintenance.group_equipment_manager]
  - label: "Buka Permintaan Maintenance"
    url: "/odoo/maintenance-requests"
    required_permissions: [base.group_user, maintenance.group_equipment_manager]
tags: [kalibrasi, alat standar, jadwal, sertifikat, maintenance]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: "Empat alat standar bernomor seri STD di Maintenance ▸ Peralatan, dengan riwayat kalibrasi 2026."
last_verified_at: "2026-12-27"
friction_level: moderate
current_step_count: 8
automation_potential: partial
friction_refs: [FRIC-MNT-01]
key_buttons: []
evidence_files:
  - addons/clickerp_hcm/models/asset.py
  - addons/clickerp_hcm/views/asset_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Teknisi | Membuat jadwal, mengirim alat, dan menyimpan sertifikat |
| Supervisor Produksi | Mengatur pekerjaan selama alatnya dikalibrasi |
| Gudang | Mengirim dan menerima alatnya |

**Dipakai saat** alat standar baru datang, atau alat lama belum punya jadwal. **Hasil akhirnya** setiap alat standar punya satu jadwal kalibrasi yang masih terbuka.

## 2. Skenario Lapangan

Pelanggan menolak hasil uji dan meminta sertifikat kalibrator suhu yang dipakai. Sertifikatnya habis dua bulan sebelumnya.

Semua alat yang diuji dalam dua bulan itu harus diperiksa ulang, termasuk yang sudah dikirim.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Maintenance ▸ Peralatan**, lalu buka satu alat yang nomor serinya berawalan STD.
2. Klik tombol **Maintenance** di atasnya untuk melihat riwayat kalibrasinya. Hapus saringan **Terbuka** bila daftarnya kosong.
3. Buat jadwal berikutnya seperti di langkah 2 sampai 4.

## 4. Langkah Penyelesaian & Titik Estafet

**Teknisi**

1. Kumpulkan sertifikat semua alat standar. Catat nomor seri, tanggal kalibrasi, dan tanggal habisnya.
2. Buka **Maintenance ▸ Maintenance ▸ Permintaan Maintenance**, lalu klik **Baru**. Isi judulnya, misalnya "Kalibrasi ulang" dan nama alatnya, lalu pilih **Peralatan**.
3. Pilih tipe **Pencegahan**, lalu isi **Tanggal Terencana** sekitar satu bulan sebelum sertifikatnya habis. Laboratorium butuh waktu.
4. Centang **Berulang**, isi setiap **12 Bulan** atau sesuai ketentuan alatnya, dan pilih **Selamanya**. Isi juga **Petugas**.
5. Di baris bawah, klik **Aktivitas** dan jadwalkan pengingat untuk diri sendiri dua minggu sebelumnya.

> **Estafet ke Supervisor Produksi:** kabari tanggal alatnya tidak ada, supaya pengujian dijadwalkan sebelum atau sesudahnya.

6. Saat alatnya dikirim, geser tahapnya ke **Dalam Proses**. Simpan alat pengganti di tempat kerja bila ada.

> **Estafet ke Gudang:** serahkan alat dengan kemasan aslinya, dan minta diperiksa lagi saat kembali.

7. Setelah kembali, lampirkan sertifikat barunya. Baca hasilnya, bukan hanya tanggalnya.
8. Ubah statusnya menjadi **Selesai**. Jadwal berikutnya terbentuk sendiri. Buka dan cocokkan tanggalnya dengan sertifikat baru, lalu buat lagi pengingatnya.

## 5. Aturan & Guardrail di Balik Layar

- **Jadwal berikutnya dibuat saat statusnya menjadi Selesai,** dan hanya untuk tipe **Pencegahan** yang dicentang **Berulang**.
- **Tanggal berikutnya dihitung dari tanggal terencana, bukan dari tanggal selesai.** Bila kalibrasinya mundur dua bulan, geser jadwal berikutnya.
- **Membatalkan permintaan menghentikan pengulangannya.** Buat jadwal baru bila alatnya masih dipakai.
- **Pengingat dan pemisahan alat dikerjakan orang.** Tempel tanggal habisnya di alat, dan pindahkan alat yang lewat jadwal dari meja uji.
- **Mendaftarkan alat baru** dilakukan Manajer SDM atau Administrator, karena daftarnya sama dengan aset karyawan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Jadwal berikutnya tidak muncul | **Berulang** belum dicentang, atau tipenya **Perbaikan** | Buat permintaan baru dengan pengaturan yang benar |
| Alat sudah lewat jadwal dan masih dipakai | Tidak ada yang memeriksa tanggalnya | Berhenti memakainya hari itu. Catat pekerjaan sejak tanggal habisnya dan bahas dengan manajer |
| Hasil kalibrasinya di luar batas | Alatnya bergeser | Jangan dipakai. Periksa ulang alat yang diuji sejak kalibrasi terakhir yang baik |
| Pelanggan meminta sertifikat | Berkasnya ada di permintaan yang sudah selesai | Buka alatnya, klik **Maintenance**, lalu hapus saringan **Terbuka** |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap alat standar punya satu permintaan kalibrasi yang masih terbuka.
- [ ] Sertifikat terakhir terlampir di permintaan yang sudah selesai.
- [ ] Tidak ada alat yang lewat jadwal di meja uji.
