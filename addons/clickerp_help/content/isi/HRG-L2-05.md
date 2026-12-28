## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf HR |
| **Dibantu oleh** | Karyawan, dan wakil perusahaan yang berwenang |
| **Dipakai saat** | Kontrak baru atau perpanjangan untuk orang di lokasi lain |
| **Yang harus sudah ada** | Kontrak dalam bentuk PDF dan alamat email karyawan |
| **Hasil akhir** | Kontrak bertanda tangan dua pihak tersimpan bersama sertifikatnya |

## 2. Skenario Lapangan

Karyawan baru bekerja di cabang. Kontrak kertasnya dikirim, ditandatangani, lalu dikirim balik. Dua minggu kemudian salinannya tidak ditemukan saat dibutuhkan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Sign ▸ Templat**, lalu pilih **Perjanjian Kerja**.
2. Lihat daftar bidangnya: jenis, peran penandatangan, dan halamannya.

Jangan klik **Kirim** saat berlatih, karena penandatangannya menerima email.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf HR**

1. Buka **Sign ▸ Templat ▸ Baru**. Unggah PDF kontraknya, lalu di tab **Bidang** pilih jenis dan perannya, dan klik halamannya di tempat tanda tangan. Geser bila kurang pas. Isi **Jenis Dokumen Karyawan** dengan **Kontrak Kerja**. Templat ini bisa dipakai lagi untuk isi kontrak yang sama.
2. Buka karyawannya di **Karyawan ▸ Manajemen**, klik menu tiga titik, lalu **Minta Tanda Tangan**.
3. Pilih templatnya. Peran **Karyawan** sudah terisi orangnya; isi wakil perusahaan di peran lainnya, lalu cocokkan.
4. **Simpan Hasil di Folder** sudah terisi **SDM**. Periksa isian lainnya, lalu klik **Kirim**.

> **Estafet ke penandatangan:** tautannya tiba lewat email. Tidak perlu akun ClickERP.

**Karyawan dan wakil perusahaan**

5. Buka tautannya, baca isinya, lalu klik **Tandatangani**. Bila ada yang tidak sesuai, klik **Tolak** dan tulis alasannya.

**Staf HR**

6. Setelah semua pihak selesai, hasilnya tersimpan sendiri di **Dokumen** karyawannya. Buka tugas yang muncul dan isi **Berlaku Sampai**.

## 5. Aturan & Guardrail di Balik Layar

- **Kontrak karyawan hanya terbaca petugas SDM**, juga bila foldernya diganti ke folder yang terbuka. Mulailah dari data karyawan, bukan dari Kontak: kontrak yang dikirim dari Kontak hanya terbaca pengirimnya dan Administrator Sign.
- **Hasilnya hanya tersimpan sendiri** bila **Jenis Dokumen Karyawan** terisi dan permintaannya dibuat dari data karyawan.
- **Hak pengirimnya tetap berlaku.** Bila ia tidak boleh mengunggah dokumen itu, tanda tangannya tetap sah dan alasannya tertulis di permintaannya.
- **Peran yang terisi sendiri** adalah yang bertanda **Untuk Pihak Dokumen** di **Sign ▸ Konfigurasi ▸ Peran**. Karyawan dan Pelanggan sudah ditandai.
- **Setiap penandatangan punya tautannya sendiri**, dan menerima salinan dokumen yang sudah lengkap.
- **Berurutan** membuat pihak kedua baru menerima tautannya setelah pihak pertama selesai.
- **Sertifikatnya** mencatat siapa yang menandatangani dan kapan. Simpan bersama kontraknya.
- **Templat yang sudah dipakai tidak bisa diubah**, supaya dokumen lama tetap cocok dengan templatnya.
- **Tanda tangan ini tidak tersertifikasi.** Untuk dokumen yang mewajibkan tanda tangan tersertifikasi, pakai penyelenggara resmi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| “Isi kontak untuk setiap penandatangan.” | Wakil perusahaan belum dipilih | Isi kontaknya di baris yang kosong |
| “Penandatangan … belum punya email.” | Karyawan baru belum punya email di datanya | Isi emailnya di data karyawan, lalu kirim lagi |
| “Templat … sudah dipakai dan tidak dapat diubah…” | Isi kontraknya berubah | Klik **Duplikat**, lalu ubah salinannya |
| Hasilnya tidak ada di Dokumen karyawan | **Jenis Dokumen Karyawan** kosong di templatnya, atau permintaannya selesai sebelum fitur ini ada | Klik **Unduh Dokumen**, lalu unggah di **Karyawan ▸ Berkas dan Aset ▸ Dokumen** |
| Karyawan menolak | Ada isi yang belum disepakati | Baca alasannya. Klik **Kembali ke Draf** bila isinya tetap, atau buat templat baru bila isinya berubah |
| Tanda tangannya menimpa tulisan | Bidangnya diletakkan di halaman hasil pindai yang miring atau dipotong | Duplikat templatnya, lalu geser bidangnya di atas halaman |
| Belum ditandatangani juga | Emailnya terlewat | Klik **Kirim Ulang / Ingatkan** |

## 7. Checklist Selesai dengan Benar

- [ ] Semua pihak sudah menandatangani.
- [ ] Hasil dan sertifikatnya ada di folder **SDM**.
- [ ] Kontraknya tercatat di dokumen karyawan dengan tanggal berakhir yang benar.
