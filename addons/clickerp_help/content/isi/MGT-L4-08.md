## 1. Kartu Identitas

| | |
|---|---|
| **Diputuskan oleh** | Direksi, untuk tarif dan dasarnya |
| **Disiapkan oleh** | Manajer SDM |
| **Diperiksa oleh** | Manajer Keuangan atau penyetuju komisi lain, bukan penyiapnya |
| **Dipakai saat** | Awal bulan, sebelum pay run |
| **Hasil akhir** | Komisi terkunci dan masuk ke slip gaji bulan berikutnya |

## 2. Skenario Lapangan

Komisi dihitung di lembar kerja dari daftar penjualan. Sales protes karena satu fakturnya terlewat. Keuangan protes karena faktur yang belum dibayar ikut dihitung.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buat satu **Skema Komisi** untuk satu sales, dengan **Berlaku Mulai** tanggal 1 bulan lalu.
2. Buka **Komisi Bulanan**, buat periode bulan lalu, lalu baca tab **Rincian**.
3. Jangan mengunci hasil latihan, karena jumlahnya masuk ke slip gaji.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Manajer SDM:** buka **Payroll ▸ Konfigurasi ▸ Gaji ▸ Skema Komisi**. Isi siapa yang memakainya, **Dihitung dari**, **Cara Bertingkat**, dan tarifnya. Tingkat pertama mulai dari 0. Ini cukup sekali.
2. **Manajer SDM:** bila satu faktur dikerjakan beberapa orang, isi **Pembagian Komisi** sampai jumlahnya 100%.
3. **Manajer SDM:** buka **Payroll ▸ Komisi ▸ Komisi Bulanan**. Periode bulan lalu disiapkan sendiri setelah ada skema.
4. **Manajer SDM:** baca pita di atasnya. Pita itu menyebut faktur lunas yang penjualnya belum punya data karyawan atau skema.
5. **Manajer SDM:** periksa tab **Rincian**. Koreksi ditambahkan sebagai baris penyesuaian dengan keterangannya.
6. **Manajer SDM:** klik **Kirim untuk Diperiksa**.

> **Estafet ke Penyetuju:** pemberitahuannya muncul di Kepegawaian Saya, bagian **Menunggu Keputusan Saya**. Penyetuju mencocokkan beberapa faktur dengan pembayarannya.

7. **Penyetuju:** klik **Setujui dan Kunci**. Jumlahnya masuk ke slip gaji mulai bulan yang tertulis di **Masuk Slip Mulai**.

## 5. Aturan & Guardrail di Balik Layar

- **Hanya faktur yang lunas penuh yang dihitung.** Uang muka dan cicilan belum menghasilkan komisi.
- **Angka dari faktur tidak bisa diketik ulang.** Perubahannya selalu berupa penyesuaian yang terlihat.
- **Penyiap dan penerima komisi tidak bisa mengunci.** Harus ada orang lain.
- **Bulannya berurutan.** Bulan berikutnya menunggu bulan sebelumnya dikunci, supaya pembayarannya tidak masuk ke bulan yang salah.
- **Retur setelah komisi dibayar ditarik kembali** di bulan berikutnya, tanpa memotong gaji pokok.
- **Skema yang sudah dipakai tidak bisa diubah.** Isi tanggal akhirnya, lalu buat skema baru.
- **Sales hanya melihat komisinya sendiri**, setelah dikunci.
- **Fitur ini baru diuji dengan data contoh.** Untuk bulan pertama, cocokkan hasilnya dengan hitungan lama.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Komisi seorang sales kosong | Akunnya belum terhubung ke data karyawan, atau skemanya tidak menyebut namanya | Lengkapi, lalu klik **Hitung Ulang** |
| Tidak bisa dikirim karena dasarnya masih perkiraan | Komisi dari margin, sedangkan modal barangnya belum pasti | Manajer Keuangan mengklik **Pastikan** di tab **Rincian** |
| "Selesaikan dulu Komisi ..." | Bulan sebelumnya belum dikunci | Selesaikan bulan yang disebut di pesannya |
| Direksi membuka Komisi Bulanan, tetapi daftarnya kosong | Isinya hanya terlihat oleh petugas payroll, Manajer Keuangan, dan penyetujunya | Bila Direksi ikut memutuskan, tambahkan namanya di Kebijakan SDM. Komisinya terlihat setelah dikirim untuk diperiksa |

## 7. Checklist Selesai dengan Benar

- [ ] Pita faktur tanpa skema sudah diperiksa.
- [ ] Setiap penyesuaian punya keterangan yang bisa dijelaskan kepada salesnya.
- [ ] Periodenya berstatus **Terkunci** sebelum pay run bulan berikutnya dibuat.
