# MASTER_ROADMAP — ClickERP

Arah pengembangan lintas modul. Catatan baru ditambahkan di bawah, dan yang lama tidak diubah. Rincian tugas ada di [DAFTAR_TUGAS](docs/DAFTAR_TUGAS.md), fitur yang belum ada di [KESENJANGAN](docs/KESENJANGAN.md), dan riwayat pengerjaan di [PROGRESS_LOG](PROGRESS_LOG.md).

## 2026-12-24 — Proyek & Tugas

Pembeda utamanya: orang cukup mengerjakan dokumennya, dan daftar kerjanya mengikuti. Alasan tiap keputusan ada di [catatan keputusan](docs/kelola-kerja/KEPUTUSAN.md).

| Tahap | Isi | Keadaan |
|---|---|---|
| 0 | Audit kode dan perbandingan 49 kemampuan | Selesai |
| 1 (P0) | Tugas dari 13 jenis dokumen, hak pelaksana, Pekerjaan Saya | Selesai |
| 2 (P0–P1) | Tugas di Kinerja Kerja dan Insights | Selesai |
| 3 (P1) | Batas per tahap, linimasa, status persetujuan di dokumen, saringan pribadi, kabar penanggung jawab baru | Selesai |
| 3a (P0) | Pekerjaan Saya terisi dari dokumen, tugas selesai bersama dokumennya; linimasa, batas tahap, hitungan kinerja, dan pengingat tugas dimatikan sejak awal | Selesai |
| 4 (P2) | Usulan langkah oleh AI, edit massal, kalender dokumen bertenggat | Belum |
| 5 (P3) | Rencana lintas proyek, siklus kerja tetap, lajur papan | Ditunda sampai ada tim yang membutuhkannya |

### Langkah berikutnya

1. Setelah dua minggu dipakai, tanyakan baris mana di Pekerjaan Saya yang tidak berguna, lalu sesuaikan daftar dokumennya.
2. Setelah 30 hari, lihat jenis dokumen mana yang benar-benar dibuatkan tugas, lalu tentukan isi tahap 4 dari sana.

## 2026-12-24 — ClickERP Insights

| Tahap | Isi | Keadaan |
|---|---|---|
| 0 | Audit arsitektur | Selesai |
| 1 | Konteks bisnis lintas modul | Selesai |
| 2 | Registri 15 proses di 11 bidang prioritas | Selesai |
| 3 | Mesin aturan dan Rule Studio | Selesai |
| 4 | Peringatan, risiko, peluang, kejanggalan, langkah berikutnya | Selesai; prediksi hanya muncul bila contohnya cukup |
| 5 | Rekomendasi dan registri tindakan | Selesai |
| 6 | Saran menurut peran dan struktur organisasi | Selesai |
| 7 | Integrasi modul | Sebagian: WhatsApp, email, dan OmniCRM belum dicoba dengan layanan nyata |
| 8 | Layar | Selesai |
| 9 | Pengujian | Selesai pada data fiktif dan salinan data harian |
| 10 | Dokumentasi | Selesai |

### Langkah berikutnya

1. Tinjau hasil 22 aturan bawaan bersama pemilik prosesnya, dan ganti penanggung jawab dokumen yang masih dipegang akun nonaktif.
2. Setelah 30 hari berjalan, buka Analitik dan jeda atau ubah aturan yang sering diabaikan.
3. Coba draf WhatsApp dan status balasan dengan nomor OmniCRM yang nyata.
4. Bila contohnya sudah cukup, bandingkan prediksi terlambat dengan kenyataannya sebelum dijadikan dasar keputusan.
5. Daftarkan dokumen Helpdesk, Layanan Lapangan, Manufaktur, dan Mutu. Saat ini bidang itu masih memakai ringkasan `@rule`.

### Sengaja tidak dibangun

- **Graph database.** Relasi yang ada cukup untuk penelusuran dua tingkat.
- **Skor keyakinan.** Yang ditampilkan adalah dasar jawabannya: fakta, dugaan, atau prediksi beserta jumlah contohnya.
- **Pengiriman pesan otomatis.** Pesan ke luar selalu dikirim oleh orang.
