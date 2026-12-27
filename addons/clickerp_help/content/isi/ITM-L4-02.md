## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Administrator | Memeriksa log, membatasi agen, dan melapor |
| Pemilik usulan | Menyetujui, menolak, atau membatalkan usulannya sendiri |
| Manajer | Menentukan pekerjaan apa yang boleh diusulkan AI |

**Dipakai saat** manajemen bertanya data apa yang berubah lewat AI, atau setiap bulan sebagai pemeriksaan rutin. **Hasil akhirnya** daftar perubahan beserta orang yang bertanggung jawab atasnya.

## 2. Skenario Lapangan

Sebuah pesanan terkonfirmasi, padahal salesnya merasa tidak pernah menekan tombolnya. Ternyata ia menyetujui satu paket usulan AI berisi lima pesanan tanpa membaca isinya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Masuk sebagai Administrator dan buka **AI ▸ Log Audit**.
2. Pakai saringan **Perubahan data**. Bila kosong, minta satu orang mencoba menyetujui satu usulan kecil lebih dulu.
3. Buka satu baris dan baca **Pengguna**, **Alat**, dan **Hasil**-nya.

## 4. Langkah Penyelesaian & Titik Estafet

**Pemeriksaan bulanan oleh Administrator**

1. Buka **AI ▸ Log Audit**, lalu pakai saringan **Perubahan data**. Kelompokkan menurut **Pengguna**.
2. Periksa baris yang jumlahnya tidak biasa. Tampilkan kolom **Argumen** untuk melihat data yang diminta.
3. Pakai saringan **Galat/ditolak**. Penolakan yang berulang biasanya berarti ada orang yang meminta di luar haknya.
4. Cari jenis **Agen berjalan otomatis**. Bila ada, cocokkan dengan aturannya di **AI ▸ Kebijakan Agen**.

> **Estafet ke pemilik usulan:** untuk baris yang meragukan, minta orangnya membuka **AI ▸ Usulan Tindakan** atau **AI ▸ Paket Tindakan** miliknya, lalu menjelaskan alasannya.

5. **Pemilik usulan:** bila hasilnya salah, klik **Batalkan Hasilnya** pada usulan itu, atau **Batalkan** pada paketnya. Lalu periksa dokumennya.

> **Estafet ke Manajer:** sampaikan jumlah perubahan, yang dibatalkan, dan yang belum bisa dijelaskan.

**Kebiasaan untuk semua orang**

6. Baca isi usulan sebelum mengklik **Setujui & Jalankan**. Yang menyetujui bertanggung jawab atas hasilnya.
7. Klik **Tolak** bila ragu, lalu kerjakan sendiri di dokumennya.

## 5. Aturan & Guardrail di Balik Layar

- **AI mengusulkan, orang yang menyetujui.** Usulan dijalankan dengan hak akses pemiliknya, jadi tidak bisa melebihi haknya.
- **Setiap orang hanya melihat usulan dan log miliknya.** Administrator bisa membaca semua log.
- **Administrator tidak bisa membuka atau menyetujui usulan orang lain.** Rincian usulannya harus ditunjukkan pemiliknya.
- **Log tidak bisa dihapus siapa pun,** termasuk Administrator.
- **Paket dijalankan sekaligus.** Bila satu langkah gagal, semuanya batal.
- **Yang bisa dibatalkan terbatas** pada konfirmasi pesanan dan posting faktur. Perubahan lain diperbaiki di dokumennya.
- **Agen otomatis tidak bisa dinyalakan sembarangan.** Perlu saklar umum, akun layanan khusus yang bukan administrator, serta batas nominal, jumlah data, dan langkah per hari.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Administrator melihat log, tetapi tidak menemukan usulannya | Usulan hanya tampil untuk pemiliknya | Minta pemiliknya membukanya bersama Anda |
| Hasil tidak bisa dibatalkan | Jenis perubahannya tidak didukung, atau dokumennya sudah dilanjutkan | Perbaiki di dokumennya dengan cara biasa |
| Kebijakan otomatis ditolak saat disimpan | Akun layanannya kosong atau punya hak administrator | Buat akun khusus dengan hak seperlunya |
| Banyak perubahan yang tidak dikenali | Ada kebijakan agen yang terlalu longgar | Ubah kebijakannya menjadi **Mati**, lalu periksa satu per satu |
| Pemilik usulan sudah keluar | Akunnya diarsipkan | Pakai **Log Audit** dan riwayat dokumennya sebagai bukti |

## 7. Checklist Selesai dengan Benar

- [ ] Semua perubahan data bulan ini punya penanggung jawab.
- [ ] Penolakan yang berulang sudah ditanyakan ke orangnya.
- [ ] Setiap kebijakan agen yang menyala masih dibutuhkan, dan batasnya masih wajar.
