## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales Proyek | Mengisi nilai, peluang menang, dan tanggal keputusan |
| Manajer Penjualan | Membaca prakiraan seluruh tim dan menanyakan yang janggal |

**Dipakai saat** rapat penjualan mingguan atau menyusun rencana kas. **Hasil akhirnya** perkiraan nilai proyek per bulan yang tanggalnya masih masuk akal.

## 2. Skenario Lapangan

Lima proyek instansi diperkirakan selesai bulan November. Direksi menyiapkan pembelian barang impor berdasarkan angka itu.

Panitia ternyata mengundurkan tiga pengumuman ke tahun anggaran berikutnya. Sales sudah tahu sejak dua minggu sebelumnya, tetapi tanggalnya tidak pernah diubah.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **CRM ▸ Laporan ▸ Prakiraan**. Peluang yang belum punya tanggal berkumpul di kolom **Tidak Ada**.
2. Buka satu, isi **Perkiraan Penutupan** bulan depan, lalu simpan.
3. Kembali ke **Prakiraan**. Kartunya sudah pindah ke kolom bulan itu.

Latihan ini mengubah data peluang. Lakukan di server latihan.

## 4. Langkah Penyelesaian & Titik Estafet

**Sales Proyek**

1. Buka **CRM ▸ Laporan ▸ Prakiraan**. Mulai dari kolom **Tidak Ada**, karena peluang di sana belum masuk ke bulan mana pun.
2. Buka peluangnya, lalu isi **Perkiraan Pendapatan** dengan nilai penawaran terakhir sebelum pajak.
3. Periksa **Probabilitas**. Ganti bila Anda punya alasan yang jelas, misalnya sudah lolos evaluasi teknis.
4. Isi **Perkiraan Penutupan** dengan tanggal pengumuman pemenang atau tanda tangan kontrak, bukan tanggal penawaran.
5. Buka **CRM ▸ Penjualan ▸ Pipeline Saya** dengan saringan **Peluang yang Terlambat**. Perbarui tanggalnya, atau tandai kalah bila sudah diputuskan.

> **Estafet ke Manajer Penjualan:** sebut proyek yang tanggalnya berpindah bulan dan sebabnya.

**Manajer Penjualan**

6. Buka **Prakiraan** dan hapus saringan **Peluang Saya**. Angka di atas setiap kolom adalah nilai yang sudah dikalikan peluang menangnya.
7. Bila beberapa proyek besar jatuh di bulan yang sama, tanyakan dasar tanggalnya satu per satu sebelum memakainya untuk rencana kas atau pembelian.

## 5. Aturan & Guardrail di Balik Layar

- **Nilai prakiraan = Perkiraan Pendapatan × Probabilitas.** Proyek 500 juta dengan peluang 40% dihitung 200 juta.
- **Probabilitas awal dihitung sistem** dari riwayat peluang serupa. Setelah Anda mengubahnya, angka Anda yang dipakai.
- **Prakiraan dimulai dari bulan berjalan.** Peluang yang tanggalnya di bulan lalu tidak tampil sampai tanggalnya diperbarui.
- **Isi penawaran tidak mengubah peluangnya.** Setelah merevisi penawaran, perbarui juga nilai di peluangnya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kartu tidak menampilkan nilai | **Perkiraan Pendapatan** masih nol | Isi dari penawaran terakhirnya |
| Proyek hilang dari Prakiraan | Tanggalnya sudah lewat | Cari di Pipeline dengan saringan **Peluang yang Terlambat** |
| Tanggal pengumuman belum diketahui | Jadwal panitia belum keluar | Isi perkiraan paling lambat yang masuk akal, lalu tulis dasarnya di catatan |
| Dua peluang untuk satu proyek | Permintaannya dicatat dua kali | Gabungkan, supaya nilainya tidak dihitung dua kali |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada proyek besar di kolom **Tidak Ada**.
- [ ] Tidak ada peluang terbuka dengan tanggal yang sudah lewat.
- [ ] Setiap proyek di bulan ini dan bulan depan punya alasan untuk tanggalnya.
