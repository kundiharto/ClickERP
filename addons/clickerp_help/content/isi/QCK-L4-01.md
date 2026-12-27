## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Teknisi | Membuat jadwal, mengirim alat, dan menyimpan sertifikat |
| Manajer Mutu | Menentukan kategori alat standar, jarak kalibrasi, dan hari pengingatnya |
| Supervisor Produksi | Mengatur pekerjaan selama alatnya dikalibrasi |
| Gudang | Mengirim dan menerima alatnya |

**Dipakai saat** alat standar baru datang, atau alat lama belum punya jadwal. **Hasil akhirnya** setiap alat standar punya satu jadwal kalibrasi yang masih terbuka.

## 2. Skenario Lapangan

Pelanggan menolak hasil uji dan meminta sertifikat kalibrator suhu yang dipakai. Sertifikatnya habis dua bulan sebelumnya.

Semua alat yang diuji dalam dua bulan itu harus diperiksa ulang, termasuk yang sudah dikirim.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Mutu ▸ Kontrol ▸ Alat Standar**. Lihat kolom **Status Kalibrasi**.
2. Buka satu alat yang nomor serinya berawalan STD. Klik tombol **Maintenance** di atasnya untuk melihat riwayatnya. Hapus saringan **Terbuka** bila daftarnya kosong.
3. Buat jadwal berikutnya seperti di langkah 2 dan 3.

## 4. Langkah Penyelesaian & Titik Estafet

**Teknisi**

1. Kumpulkan sertifikat semua alat standar. Catat nomor seri, tanggal kalibrasi, dan tanggal habisnya.
2. Buka **Mutu ▸ Kontrol ▸ Alat Standar**, lalu klik **Jadwalkan** pada alat yang **Belum Dijadwalkan**. Judul, petugas, dan pengulangannya sudah terisi.
3. Ganti **Tanggal Terencana** menjadi sekitar satu bulan sebelum sertifikatnya habis, karena laboratorium butuh waktu. Lalu simpan.

> **Estafet ke Supervisor Produksi:** kabari tanggal alatnya tidak ada, supaya pengujian dijadwalkan sebelum atau sesudahnya.

4. Saat mendekati jadwal, permintaannya muncul sendiri di **Pekerjaan Saya**. Buka dari sana.
5. Saat alatnya dikirim, geser tahapnya ke **Dalam Proses**. Simpan alat pengganti di tempat kerja bila ada.

> **Estafet ke Gudang:** serahkan alat dengan kemasan aslinya, dan minta diperiksa lagi saat kembali.

6. Setelah kembali, lampirkan sertifikat barunya. Baca hasilnya, bukan hanya tanggalnya.
7. Ubah statusnya menjadi **Selesai**. Jadwal berikutnya terbentuk sendiri. Buka dan cocokkan tanggalnya dengan sertifikat baru.

## 5. Aturan & Guardrail di Balik Layar

- **Yang diingatkan adalah alat di kategori yang dicentang Ingatkan Kalibrasi.** Manajer Mutu mengaturnya di **Mutu ▸ Konfigurasi ▸ Aturan Kalibrasi**, bersama jumlah hari pengingatnya.
- **Pengingatnya tampil di Insights** untuk Manajer Mutu dan teknisi alatnya, termasuk alat yang belum punya jadwal.
- **Alat yang lewat jadwal memunculkan peringatan saat dipilih di pemeriksaan mutu,** dan keadaannya ikut tersimpan di hasil uji. Ujinya tidak ditahan, jadi alatnya tetap harus dipindahkan dari meja uji.
- **Tanggal berikutnya dihitung dari tanggal terencana, bukan dari tanggal selesai.** Bila kalibrasinya mundur dua bulan, geser jadwal berikutnya.
- **Membatalkan permintaan menghentikan pengulangannya.** Alatnya kembali berstatus **Belum Dijadwalkan**.
- **Mendaftarkan alat baru** dilakukan Manajer SDM atau Administrator, karena daftarnya sama dengan aset karyawan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Menu **Mutu** atau tombol **Jadwalkan** tidak tampil | Akun Anda bukan Petugas Mutu | Minta Petugas Mutu menjadwalkannya. Permintaannya tetap muncul di **Pekerjaan Saya** Anda |
| Alatnya tidak ada di **Alat Standar** | Kategorinya belum dicentang **Ingatkan Kalibrasi** | Minta Manajer Mutu menyalakannya |
| Jadwal berikutnya tidak muncul | Permintaannya dibuat sendiri tanpa **Berulang**, atau tipenya **Perbaikan** | Klik **Jadwalkan** di **Alat Standar** |
| Alat sudah lewat jadwal dan masih dipakai | Pengingatnya diabaikan | Berhenti memakainya hari itu. Catat pekerjaan sejak tanggal habisnya dan bahas dengan manajer |
| Hasil kalibrasinya di luar batas | Alatnya bergeser | Jangan dipakai. Periksa ulang alat yang diuji sejak kalibrasi terakhir yang baik |
| Pelanggan meminta sertifikat | Berkasnya ada di permintaan yang sudah selesai | Buka alatnya, klik **Maintenance**, lalu hapus saringan **Terbuka** |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada alat berstatus **Belum Dijadwalkan** atau **Lewat Jadwal**.
- [ ] Sertifikat terakhir terlampir di permintaan yang sudah selesai.
- [ ] Tidak ada alat yang lewat jadwal di meja uji.
