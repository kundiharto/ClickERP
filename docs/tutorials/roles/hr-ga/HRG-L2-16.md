---
id: HRG-L2-16
title: "Promosi, mutasi, atau pindah departemen mulai tanggal tertentu"
summary: "Jabatan, departemen, dan atasan berganti pada tanggalnya, sementara riwayat lamanya tetap bisa dilihat."
primary_role: hr-ga
related_roles: [manajer-direksi, it-markom]
department: "SDM"
level: L2
category: variation
modules: [hr, clickerp_hcm_growth]
menu_paths:
  - "Karyawan ▸ Manajemen"
deep_links:
  - label: "Buka Karyawan"
    url: "/odoo/employees"
    required_permissions: [hr.group_hr_user]
tags: [promosi, mutasi, pindah departemen, naik jabatan, ganti atasan, perjalanan karyawan]
required_permissions: [hr.group_hr_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Data seorang karyawan yang punya lebih dari satu tanggal di kanan atas formulirnya."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: ["Perjalanan"]
evidence_files:
  - addons/clickerp_hcm_growth/models/journey.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Atasan lama dan atasan baru |
| **Dipakai saat** | Karyawan naik jabatan, pindah bagian, atau berganti atasan |
| **Yang harus sudah ada** | Keputusan tertulis yang memuat tanggal berlakunya |
| **Hasil akhir** | Data barunya berlaku pada tanggalnya, dan persetujuannya masuk ke atasan yang benar |

## 2. Skenario Lapangan

Seorang sales naik menjadi supervisor mulai awal bulan. Jabatannya diganti, tetapi atasannya lupa diubah.

Selama dua bulan pengajuan cutinya masih masuk ke manajer lama, yang mengira itu bukan urusannya lagi.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu karyawan, lalu klik **Perjalanan**. Semua perubahan jabatan, kontrak, dan penilaiannya tersusun menurut tanggal.
2. Buka tab **Kerja** dan lihat **Departemen**, **Jabatan Kerja**, dan **Manajer**. Cukup dibaca.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka data karyawannya, klik **+** di kanan atas, lalu pilih tanggal berlakunya. Tanggalnya boleh di masa depan.
2. Pastikan tanggal baru itu yang sedang dipilih di kanan atas. Buka tab **Kerja**, lalu ubah **Departemen** dan **Jabatan Kerja**.
3. **Ganti juga Manajer-nya.** Isian ini tidak ikut berubah saat departemennya diganti.
4. Bila gajinya naik, ubah di tab **Penggajian** pada tanggal yang sama. Panduannya ada di [naik gaji di tengah bulan](/help/HRG-L2-04).
5. Lampirkan surat keputusannya di dokumen karyawan.

> **Estafet ke administrator:** minta peran akunnya disesuaikan pada tanggal berlakunya. Peran lama yang tidak dipakai lagi harus dilepas.

6. Bila orangnya kini punya bawahan, buka data tiap bawahannya dan ganti **Manajer**-nya.

## 5. Aturan & Guardrail di Balik Layar

- **Tanggal yang dipilih di kanan atas menentukan data mana yang diubah.** Salah pilih berarti mengubah riwayat.
- **Hak akses tidak mengikuti jabatan.** Naik jabatan tidak otomatis membuka layar baru, dan pindah bagian tidak menutup layar lama.
- **Persetujuan cuti dan pengajuan lain mengikuti Manajer.** Karena itu langkah 3 paling penting.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Jabatannya langsung berubah hari ini | Yang diubah versi yang sedang berjalan | Kembalikan isinya, lalu buat versi baru dengan **+** |
| Pengajuan cutinya masih ke atasan lama | **Manajer** belum diganti | Ganti sekarang, lalu minta atasan lama memutuskan yang sudah terlanjur masuk |
| Promosinya batal | Versinya sudah dibuat untuk tanggal nanti | Buka versi itu, lalu kembalikan isinya seperti semula sebelum tanggalnya tiba |
| Mutasinya ke cabang lain | Lokasi dan jam kerjanya ikut berubah | Ubah juga lokasi kerja dan jam kerjanya di versi yang sama |

## 7. Checklist Selesai dengan Benar

- [ ] **Perjalanan** menampilkan perubahan itu pada tanggal yang benar.
- [ ] **Manajer**-nya sudah orang yang baru.
- [ ] Peran akunnya sudah disesuaikan.
