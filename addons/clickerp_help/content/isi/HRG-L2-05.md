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

1. Buka **Sign ▸ Templat ▸ Baru**. Unggah PDF kontraknya, lalu tambahkan bidang tanda tangan untuk setiap pihak beserta halaman dan posisinya. Templat ini bisa dipakai lagi untuk isi kontrak yang sama.
2. Buka karyawannya di **Karyawan ▸ Manajemen**, klik menu tiga titik, lalu **Minta Tanda Tangan**.
3. Pilih templatnya. Karyawan sudah terisi di baris pertama; isi wakil perusahaan di baris berikutnya. Pastikan perannya tidak tertukar.
4. **Simpan Hasil di Folder** sudah terisi **SDM**. Periksa isian lainnya, lalu klik **Kirim**.

> **Estafet ke penandatangan:** tautannya tiba lewat email. Tidak perlu akun ClickERP.

**Karyawan dan wakil perusahaan**

5. Buka tautannya, baca isinya, lalu klik **Tandatangani**. Bila ada yang tidak sesuai, klik **Tolak** dan tulis alasannya.

**Staf HR**

6. Setelah statusnya selesai, buka permintaannya di **Sign ▸ Dokumen**, lalu klik **Unduh Dokumen**.
7. Buka **Karyawan ▸ Berkas dan Aset ▸ Dokumen ▸ Baru**. Pilih karyawannya dan jenis **Kontrak Kerja**, isi tanggalnya, lalu unggah berkasnya.

## 5. Aturan & Guardrail di Balik Layar

- **Kontrak karyawan hanya terbaca petugas SDM**, juga bila foldernya diganti ke folder yang terbuka. Mulailah dari data karyawan, bukan dari Kontak: kontrak yang dikirim dari Kontak hanya terbaca pengirimnya dan Administrator Sign.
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
| Karyawan menolak | Ada isi yang belum disepakati | Baca alasannya. Klik **Kembali ke Draf** bila isinya tetap, atau buat templat baru bila isinya berubah |
| Belum ditandatangani juga | Emailnya terlewat | Klik **Kirim Ulang / Ingatkan** |

## 7. Checklist Selesai dengan Benar

- [ ] Semua pihak sudah menandatangani.
- [ ] Hasil dan sertifikatnya ada di folder **SDM**.
- [ ] Kontraknya tercatat di dokumen karyawan dengan tanggal berakhir yang benar.
