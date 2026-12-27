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

> **Estafet ke karyawan:** jadwalnya tiba lewat email dan tampil di **Planning ▸ Jadwal ▸ Jadwal Saya**.

**Karyawan**

7. Buka **Planning ▸ Jadwal ▸ Shift Terbuka**, lalu klik **Saya Ambil** pada shift yang sanggup diisi.

## 5. Aturan & Guardrail di Balik Layar

- **Satu orang tidak bisa memegang dua shift yang bertabrakan.** Sistem menolak dan menyebut namanya.
- **Bingkai merah di jadwal berarti bentrok dengan cuti.** Tanda lonceng berarti shiftnya berubah dan orangnya belum dikabari.
- **Pengulangan melewati tanggal yang bentrok.** Tanggalnya disebut di shift pertama, di kotak **Hasil pengulangan**.
- **Shift terbuka hanya bisa diambil orang yang memiliki perannya.**
- **Cuti yang disetujui setelah jadwal dibuat** mengubah shift orang itu menjadi shift terbuka, supaya bisa diambil rekannya.
- **Tidak bisa hadir?** Klik **Minta Tukar** di shift sendiri. Rekan yang perannya sama dan jamnya kosong bisa mengambilnya.
- **Yang menyusun dan menerbitkan jadwal** hanya Manajer SDM dan Manajer Layanan. Staf HR bisa membacanya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| “…sudah punya shift yang bentrok pada waktu tersebut” | Orang itu sudah dijadwalkan di jam yang sama | Ubah jamnya, atau pilih orang lain |
| “Isi email kerja untuk: …” | Email kerja orang itu kosong | Isi di data karyawannya. Bila mendesak, klik **Terbitkan Saja** dan kabari orangnya langsung |
| “Anda tidak memiliki peran …” saat mengambil shift | Perannya belum terdaftar | Manajer SDM menambahkannya di **Planning ▸ Konfigurasi ▸ Peran** |
| Karyawan tidak melihat menu **Planning** | Perannya tidak mencakup jadwal | Jadwalnya tetap tiba lewat email. Bila ia perlu mengambil shift terbuka, minta Administrator menambahkan aksesnya |
| Tanda lonceng tidak hilang setelah **Kabarkan Perubahan** | Email kerja orang itu kosong | Isi emailnya di data karyawan, lalu klik lagi. Bila mendesak, kabari langsung |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada shift pada hari cuti orangnya.
- [ ] Semua shift minggu itu berstatus **Terbit**, dan tidak ada tanda lonceng yang tersisa.
- [ ] Setiap shift terbuka sudah ada yang mengambil sebelum harinya tiba.
