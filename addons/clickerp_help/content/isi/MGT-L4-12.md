## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer Penjualan | Membandingkan, mencoba aturan, dan memutuskan |
| Sales | Tidak ada. Inquiry tetap dikerjakan seperti biasa |

**Dipakai saat** pengingat **Tinjau Pembagian Prospek** muncul, atau saat pembagian prospek terasa timpang. **Hasil akhirnya** keputusan: aturannya sudah pas, atau perlu diubah dulu.

## 2. Skenario Lapangan

Dua sales mengeluh jarang mendapat prospek baru, sedangkan satu orang kewalahan. Tidak ada angka yang bisa ditunjukkan, jadi pembicaraannya berputar di perasaan.

Mode bayangan sudah berjalan dua minggu. Tiap prospek punya catatan: siapa yang menanganinya, siapa yang akan dipilih sistem, dan apa sebabnya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Simulasi Pembagian**, lalu klik **Jalankan** tanpa mengubah apa pun.
2. Bandingkan kolom **Kenyataan** dan **Simulasi** tiap sales.
3. Ubah **Pengaruh Indeks Performa** ke **Tidak dipakai**, jalankan lagi, dan lihat siapa yang bergeser.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Perbandingan Pembagian**. Lihat siapa yang batangnya paling berbeda antara **Kenyataan** dan **Usulan Sistem**.
2. Buka **Usulan Pembagian**, saring **Berbeda dari Kenyataan**, lalu buka beberapa. Baca sebabnya di bagian atas, dan sebab tiap calon di **Semua Calonnya**.
3. Ada usulan yang keliru karena keahliannya? Klik **Buat Aturan Khusus** di usulan itu. Kebutuhan dan salesnya sudah terisi. Sisakan kata yang khas, pilih **Hanya mereka** atau **Mereka didahulukan**, lalu simpan.
4. Bagiannya terlalu condong ke satu orang? Coba angka lain di **Simulasi Pembagian**, lalu klik **Jalankan**.
5. Hasilnya cocok? Klik **Jadikan Aturan yang Berlaku**. Usulan berikutnya memakai aturan itu.

> **Estafet ke ketua tim:** bicarakan hasilnya dengan ketua tim sebelum pembagian otomatis dipertimbangkan.

## 5. Aturan & Guardrail di Balik Layar

- **Tidak ada penanggung jawab yang berubah.** Usulan, perbandingan, dan simulasi hanya mencatat dan menghitung.
- **Pelanggan yang masih dilayani tidak dibagi.** Yang terlindungi tetap ke PJ-nya, dan yang permintaannya masih terbuka tetap ke sales yang melayaninya.
- **Indeks rendah tidak menutup kesempatan.** Selama tersedia dan sanggup, setiap sales tetap mendapat bagian.
- **Tanpa acakan.** Keadaan yang sama selalu menghasilkan pilihan yang sama.
- **Usulan yang sudah tercatat tidak bisa diubah,** dan aturan yang dipakainya ikut tersimpan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Usulan Pembagian kosong | Belum ada Inquiry baru sejak bayangannya menyala | Tunggu, atau pakai **Simulasi Pembagian** untuk prospek yang sudah lewat |
| Seorang sales tidak pernah diusulkan | Ia ditandai tidak ikut menerima prospek, atau selalu penuh | Periksa tab **Kapasitas** miliknya di **Performa dan Beban** |
| Hasilnya **Belum Ada yang Bisa** | Semua calon penuh, cuti, atau bukan pemegang bidangnya | Baca kolom **Syarat** tiap calon |
| Sebagian besar **Tetap ke PJ-nya** | Pelanggannya memang pelanggan lama | Wajar. Yang dibagi hanya pelanggan baru dan yang sudah tidak terlindungi |
| **Jadikan Aturan yang Berlaku** hilang | Isiannya diubah setelah simulasi dijalankan | Klik **Jalankan** lagi, lihat hasilnya, baru terapkan |
| Tombolnya **Buka Aturan Khususnya** | Yang menanganinya ditolak oleh aturan **Hanya mereka** yang sudah ada | Klik, lalu tambahkan namanya di aturan itu bila memang memegang bidangnya |
| Aturan khusus tidak pernah kena | Katanya terlalu lengkap, atau kotanya ikut diisi padahal bidangnya berlaku di mana saja | Sisakan kata yang khas, dan kosongkan kotanya |
| Hasilnya **Gagal Dihitung** | Ada galat saat menghitung | Dicoba lagi sendiri tiap jam, paling banyak lima kali |
| Ingin berhenti | | Pilih **Mati** di **Konfigurasi ▸ Performa dan Beban Sales**, tab **Pembagian Prospek** |

## 7. Checklist Selesai dengan Benar

- [ ] Beberapa usulan yang berbeda sudah dibaca sebabnya.
- [ ] Bidang yang hanya dikuasai orang tertentu sudah punya Aturan Khusus.
- [ ] Aturan baru sudah disimulasikan sebelum dijadikan aturan yang berlaku.
