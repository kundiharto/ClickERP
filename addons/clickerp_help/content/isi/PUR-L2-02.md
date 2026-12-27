## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Pembelian |
| **Dibantu oleh** | Keuangan (memeriksa kurs dan tarif) dan Penjualan (memakai hasilnya) |
| **Dipakai saat** | Harga pemasok dalam mata uang asing dan barangnya diimpor |
| **Yang harus sudah ada** | Kutipan pemasok yang sudah diverifikasi |
| **Hasil akhir** | Biaya per unit sampai di gudang, dalam rupiah, yang sudah disetujui |

## 2. Skenario Lapangan

Harga pabrik 1.000 dolar. Dikalikan kurs, ditambah laba, lalu ditawarkan ke pelanggan.

Barangnya datang bersama tagihan ongkos kapal, asuransi, dan bea masuk. Labanya habis sebelum barangnya keluar dari pelabuhan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu **Analisis Biaya** yang sudah disetujui.
2. Di tab **Komponen Biaya**, lihat mana yang bertanda **Ikut Biaya Mendarat** dan mana yang tidak.
3. Buka tab **Hasil**, lalu bandingkan dengan **Harga Kutipan / Unit**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka kutipan pemasoknya. Di baris produknya, klik **Analisis Biaya**.
2. Periksa **Jumlah Dasar Perhitungan**. Ongkos angkut dibagi ke jumlah ini, jadi isi jumlah yang benar-benar akan dibeli.
3. Periksa kursnya. Kurs terisi dari tabel kurs, lengkap dengan tanggalnya.
4. Isi komponennya: ongkos angkut, asuransi, dan **tarif bea masuk** sesuai kode HS. Untuk barang yang mirip, pakai **Salin Komponen Terakhir**.
5. Hilangkan tanda **Asumsi** dari angka yang sudah pasti. Biarkan pada yang masih perkiraan.
6. Baca tab **Hasil**, lalu klik **Ajukan ke Finance**.
7. Setelah disetujui, klik **Pakai di Versi Penawaran**, supaya harga jualnya dihitung dari biaya ini.

> **Estafet ke Keuangan:** permintaannya ada di menu Persetujuan. Periksa kurs, tarif bea masuk, dan angka yang masih bertanda asumsi sebelum menyetujui.

> **Estafet ke Penjualan:** harga jual dari versi penawaran itu sudah menutup biaya impornya. Sales melihat harga jualnya, bukan rincian biayanya.

> **Setelah barangnya datang:** klik **Biaya Impor** di penerimaannya. Komponen dari analisis ini terisi sebagai perkiraan, lalu diganti dengan tagihan yang sebenarnya. Tombolnya tampil bila Biaya Impor sudah diaktifkan perusahaan.

## 5. Aturan & Guardrail di Balik Layar

- **PPN impor dan PPh 22 tidak masuk biaya mendarat**, karena bisa diperhitungkan kembali. Keduanya tetap tampil sebagai uang yang harus disiapkan.
- **Tarif bea masuk 0 berarti belum diisi**, bukan bebas bea. Periksa kode HS-nya.
- **Kurs manual wajib disertai alasan.**
- **Masa berlaku biaya tidak boleh melewati masa berlaku kutipannya.**
- **Analisis yang sudah diajukan terkunci.** Bila angkanya berubah, klik **Buat Analisis Baru**.
- **Yang menyetujui biaya tidak menyetujui harga jualnya juga**, supaya ada dua pasang mata.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Biaya per unit terlalu tinggi | Jumlah dasarnya 1, sehingga ongkos angkut ditanggung satu unit | Isi jumlah yang akan dibeli |
| Biaya per unit terlalu rendah | Bea masuk masih 0 | Isi tarif sesuai kode HS |
| Muncul tanda dasar biayanya berubah | Kurs atau harga kutipannya bergeser | Klik **Buat Analisis Baru** sebelum dipakai menawar |
| Ongkos kapal belum pasti | Penawaran ekspedisinya belum ada | Isi perkiraan yang aman dan biarkan bertanda asumsi |
| Kurs tidak terisi | Tabel kursnya belum diperbarui | Minta Keuangan memeriksanya, atau pakai kurs manual dengan alasan |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah dasarnya sama dengan jumlah yang akan dibeli.
- [ ] Ongkos angkut, asuransi, dan bea masuk terisi.
- [ ] Angka yang masih perkiraan bertanda asumsi.
- [ ] Analisisnya sudah disetujui sebelum harga jualnya dikirim.
