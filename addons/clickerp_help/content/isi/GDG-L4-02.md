## 1. Kartu Identitas

| | |
|---|---|
| **Dimulai oleh** | Gudang, dengan memvalidasi penerimaan barang impor |
| **Diisi oleh** | Pembelian |
| **Dibukukan oleh** | Akuntan |
| **Yang harus sudah ada** | Biaya Impor sudah diaktifkan Administrator atas persetujuan Keuangan, dan tagihan ongkosnya sudah dicatat |
| **Hasil akhir** | Nilai stok memuat ongkos kirim dan bea masuknya |

## 2. Skenario Lapangan

Alat dari luar negeri dicatat sebesar harga pabrik. Ongkos kapal dan bea masuknya datang belakangan, lalu dicatat sebagai biaya biasa.

Di laporan, labanya tampak besar. Penjualan memberi diskon berdasarkan angka itu, padahal barangnya hampir tidak untung.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penerimaan Perlu Biaya Impor**. Bila daftarnya kosong, fiturnya belum diaktifkan atau semua penerimaan sudah diisi.
2. Buka satu penerimaan, lalu klik **Biaya Impor**. Bila ada Analisis Biaya yang disetujui, perkiraannya sudah terisi.
3. Lihat kolom **Tagihan / Jurnal** yang masih kosong, lalu klik **Batalkan Draf**.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Gudang:** hitung barang yang datang, lalu validasi penerimaannya sesuai jumlah yang diterima.

> **Estafet ke Pembelian:** penerimaannya muncul sendiri di **Penerimaan Perlu Biaya Impor**.

2. **Pembelian:** buka penerimaannya, lalu klik **Biaya Impor** di deretan tombol atas. Bila tidak tampak, klik **Selengkapnya**. Bila satu kiriman memuat beberapa penerimaan, buka packing list-nya dan klik **Biaya Impor** di sana supaya ongkosnya dibagi dalam satu dokumen. Periksa jenis biayanya.
3. **Pembelian:** di setiap baris, pilih tagihan yang sebenarnya di kolom **Tagihan / Jurnal**. Jumlahnya mengikuti tagihan itu.
4. **Pembelian:** pilih **Dibagi Menurut**. Ongkos kirim biasanya menurut berat atau volume, bea masuk menurut nilai barang.

> **Estafet ke Akuntan:** isiannya tersimpan sebagai draf, dan penerimaannya berstatus **Menunggu Akuntan**. Beri tahu nomornya.

5. **Akuntan:** buka **Biaya Impor**, lalu baca **Pratinjau**: tambahan tiap barang, nilai baru per unit, dan jurnalnya.
6. **Akuntan:** cocokkan jumlahnya dengan tagihan ekspedisi dan dokumen bea masuk.
7. **Akuntan:** klik **Bukukan ke Stok**. Status penerimaannya menjadi **Sudah dibagi**.

## 5. Aturan & Guardrail di Balik Layar

- **Angka perkiraan tidak bisa dibukukan.** Setiap baris harus menunjuk tagihan atau jurnal yang sudah diposting.
- **Satu biaya hanya dibagi sekali.** Tagihan yang sudah dibagi juga tidak bisa dikembalikan ke draf.
- **Barang yang sudah keluar ikut dihitung.** Bagian biayanya masuk ke harga pokok penjualan.
- **PPN impor dan PPh 22 tidak dimasukkan**, karena bisa diperhitungkan kembali.
- **Hanya Akuntan yang membukukan dan membatalkan.** Pembelian menyiapkan isiannya.
- **Barang yang memakai harga standar tidak ikut dibagi.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Biaya impor ke nilai stok belum diaktifkan…" | Pengaturannya masih mati | Minta Keuangan menyetujui metodenya dulu, lalu Administrator mengaktifkannya |
| "Baris … masih perkiraan" | Tagihannya belum dipilih | Pilih tagihannya. Bila biayanya memang tidak ada, hapus barisnya |
| Tagihannya tidak muncul di pilihan | Masih draf, atau sudah dibagi di penerimaan lain | Minta Akuntan mengonfirmasi tagihannya, atau periksa pembagian sebelumnya |
| Satu tagihan ongkos untuk beberapa kedatangan | Barangnya datang bertahap | Pilih semua penerimaannya di satu Biaya Impor, lalu bagi sekali |
| Pembagiannya keliru dan sudah dibukukan | Salah tagihan atau salah dasar pembagian | Akuntan mengklik **Batalkan Pembagian**, lalu diisi ulang |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap baris biaya punya tagihannya.
- [ ] Jumlah yang dibagi sama dengan jumlah tagihan ekspedisi dan bea masuk.
- [ ] Penerimaannya tidak ada lagi di **Penerimaan Perlu Biaya Impor**.
