## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Pengelola server |
| **Dibantu oleh** | Pimpinan, yang menentukan berapa jam data yang boleh hilang |
| **Dipakai saat** | Sejak hari pertama dipakai, lalu setiap malam |
| **Yang harus sudah ada** | Tempat penyimpanan kedua di luar komputer server |
| **Hasil akhir** | Data bisa dikembalikan dalam hitungan jam, dan itu sudah pernah dibuktikan |

## 2. Skenario Lapangan

Komputer server rusak di hari Jumat. Cadangannya ada, di folder sebelah, di komputer yang sama.

Data enam bulan harus dimasukkan ulang dari kertas dan ingatan.

## 3. Latihan Langsung di Data Sandbox 2026

Tidak ada tombolnya di aplikasi. Latihannya adalah langkah 5: pulihkan cadangan terakhir ke database percobaan, **bukan** ke database yang dipakai.

## 4. Langkah Penyelesaian & Titik Estafet

1. Tanyakan ke pimpinan: berapa jam data yang boleh hilang? Untuk kebanyakan perusahaan, satu malam sekali sudah cukup.
2. **Cadangkan dua hal sekaligus:** database dan berkas lampirannya. Salah satunya saja tidak cukup. Perintahnya ada di petunjuk pemasangan, bagian **Mencadangkan dan memulihkan**.
3. Jadwalkan tiap malam, dengan nama yang memuat tanggal dan jam.
4. Salin ke tempat kedua yang terpisah, misalnya disk luar yang dicabut atau penyimpanan awan milik perusahaan. Kunci dengan kata sandi, karena isinya termasuk gaji.
5. **Sebulan sekali, coba pulihkan** ke database percobaan. Buka, lalu cocokkan jumlah faktur dan nilai stoknya. Catat berapa lama pemulihannya.
6. Hapus yang sudah lama dengan pola tetap, misalnya simpan tujuh harian, empat mingguan, dan dua belas bulanan. Periksa sisa ruang disknya.
7. Simpan petunjuk pemulihan di luar server, dan pastikan orang kedua bisa menjalankannya.

> **Estafet ke pimpinan:** laporkan tiap bulan: tanggal cadangan terakhir, tanggal uji pemulihan, dan lamanya.

## 5. Aturan & Guardrail di Balik Layar

- **Aplikasi tidak mencadangkan dirinya sendiri.** Bila belum dijadwalkan, berarti belum ada.
- **Cadangan yang belum pernah dipulihkan belum bisa dipercaya.**
- **Database percobaan bisa mengirim email sungguhan.** Matikan server email dan tugas terjadwalnya sebelum dibuka.
- **Kunci sandi data pribadi disimpan terpisah.** Tanpa kunci itu, data pribadi di cadangan tidak bisa dibaca.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Disknya penuh, dan cadangannya berhenti diam-diam | Yang lama tidak dihapus | Terapkan langkah 6, dan minta pemberitahuan bila gagal |
| Lampirannya hilang setelah dipulihkan | Hanya databasenya yang dicadangkan | Cadangkan keduanya pada waktu yang sama |
| Data terhapus tidak sengaja, tetapi servernya baik | Hanya satu dokumen | Pulihkan ke database percobaan, lalu salin yang hilang saja |
| Orang yang tahu caranya sedang cuti | Hanya satu orang | Kerjakan langkah 7 |

## 7. Checklist Selesai dengan Benar

- [ ] Cadangan tadi malam ada di dua tempat.
- [ ] Uji pemulihan terakhir kurang dari sebulan yang lalu.
- [ ] Ada dua orang yang bisa memulihkannya.
