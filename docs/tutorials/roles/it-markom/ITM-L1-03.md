---
id: ITM-L1-03
title: "Rapat dan kalender bersama tanpa bertanya siapa yang kosong"
summary: "Undang orangnya dari Kalender, sertakan tujuannya, dan catat hasilnya di tempat yang bisa dicari."
primary_role: it-markom
related_roles: [sales-b2b, admin-sales-cs, finance, purchasing, gudang, teknisi-qc, produksi, hr-ga, manajer-direksi]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [calendar, clickerp_knowledge]
menu_paths:
  - "Kalender ▸ Kalender"
  - "Knowledge ▸ Artikel"
deep_links:
  - label: "Buka Kalender"
    url: "/odoo/calendar"
    required_permissions: [base.group_user]
  - label: "Buka Knowledge"
    url: "/odoo/action-clickerp_knowledge.action_article"
    required_permissions: [base.group_user]
tags: [rapat, kalender, undangan, meeting, notulen, jadwal]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: "Kalender minggu ini milik Anda sendiri."
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - docs/modul/produktivitas.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Semua karyawan |
| **Dipakai saat** | Perlu berbicara dengan dua orang atau lebih |
| **Yang harus sudah ada** | Tujuan rapatnya, dalam satu kalimat |
| **Hasil akhir** | Semua peserta datang siap, dan keputusannya tertulis |

## 2. Skenario Lapangan

Rapat dijadwalkan lewat chat grup. Dua orang tidak membacanya, dan satu orang ternyata sedang di lokasi pelanggan.

Rapatnya tetap berjalan. Seminggu kemudian topik yang sama dibahas lagi, karena tidak ada yang mencatat keputusannya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kalender**. Di samping kanan, tambahkan nama satu rekan di **Meeting dengan** untuk melihat jadwalnya.
2. Klik satu jam kosong untuk melihat isiannya, lalu tutup tanpa menyimpan. Undangan yang tersimpan langsung sampai ke pesertanya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Kalender**, lalu tambahkan nama pesertanya di samping kanan. Cari jam yang kosong untuk semuanya.
2. Klik jam itu. Isi judul yang menyebut **keputusan yang dicari**, misalnya "Pilih ekspedisi untuk luar Jawa".
3. Tambahkan pesertanya. Undang yang memang harus memutuskan atau mengerjakan, bukan semua orang.
4. Isi tempat atau tautan panggilan videonya, lalu tambahkan pengingat 15 menit sebelumnya.
5. **Peserta:** jawab **Terima**, **Mungkin**, atau **Tolak** di hari yang sama. Bila menolak, sebutkan siapa penggantinya.
6. Tulis keputusannya di **Knowledge** dengan templat **Notulen Rapat**: apa yang diputuskan, siapa yang mengerjakan, dan kapan.

> **Estafet ke penanggung jawabnya:** buat tugas untuk tiap keputusan sebelum rapatnya bubar.

## 5. Aturan & Guardrail di Balik Layar

- **Rekan bisa melihat jadwal Anda.** Untuk urusan pribadi, ubah privasinya menjadi **Pribadi**. Orang lain hanya melihat bahwa Anda sibuk.
- **Cuti yang disetujui dan kunjungan ke pelanggan** sebaiknya terlihat di kalender, jadi catat keduanya.
- **Pemberitahuan lewat email** hanya terkirim bila server email perusahaan sudah disetel.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pesertanya tidak datang | Belum menjawab undangan | Tanyakan sehari sebelumnya, atau jadwalkan ulang |
| Rapat rutin terasa sia-sia | Tidak ada yang diputuskan | Hapus pengulangannya. Ganti dengan pesan tertulis |
| Jamnya bergeser satu jam atau lebih | Zona waktu akunnya salah | Betulkan di pengaturan profil Anda |
| Janji dengan pelanggan | Bukan rapat internal | Pakai layar **Janji Temu**, supaya pelanggan mendapat undangannya |

## 7. Checklist Selesai dengan Benar

- [ ] Judul rapatnya menyebut keputusan yang dicari.
- [ ] Setiap keputusan punya nama dan tanggal.
