## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Orang yang memegang laci kas |
| **Dipakai saat** | Ada pengeluaran tunai kecil, dan saat uang di laci hampir habis |
| **Yang harus sudah ada** | Jurnal Kas Kecil, batas isi laci, dan bon tiap pengeluaran |
| **Hasil akhir** | Saldo Kas Kecil sama dengan uang yang dihitung di laci |

## 2. Skenario Lapangan

Laci kas diisi dua juta tiap bulan. Bonnya ada yang hilang, dan sebagian ditulis di kertas kosong.

Saat laci dihitung, uangnya kurang tiga ratus ribu. Tidak ada yang tahu hari mana mulai selisih.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Dashboard** akuntansi, lalu lihat saldo di kartu **Kas Kecil**.
2. Buka **Entri Jurnal**, saring jurnal **Kas Kecil**, lalu buka satu entri. Baca baris biaya dan baris kasnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Tiap uang keluar, pemegang laci meminta bon dan menulis keperluannya di belakangnya.
2. **Seminggu sekali,** hitung uang di laci. Uang ditambah bon harus sama dengan isi awalnya.

> **Estafet ke Akuntan:** serahkan bon yang sudah dikelompokkan, beserta hasil hitungannya.

3. Buka **Entri Jurnal ▸ Baru**, lalu pilih jurnal **Kas Kecil**.
4. Isi satu baris debit untuk tiap jenis biaya, lalu satu baris kredit ke akun **Kas** sebesar jumlahnya. Lampirkan foto bonnya, lalu klik **Rekam** atau **Konfirmasi**.
5. **Mengisi ulang:** tarik uang dari bank sebesar yang terpakai. Setelah mutasinya diimpor, buka **Rekonsiliasi**, pilih penarikan itu, lalu bukukan ke akun **Kas** lewat **Selisih / akun**.
6. Cocokkan saldo **Kas Kecil** di **Dashboard** dengan uang di laci.

## 5. Aturan & Guardrail di Balik Layar

- **Pakai entri jurnal, bukan tombol Bayar dengan jurnal Kas Kecil.** Pembayaran seperti itu mengendap di Pembayaran Dalam Proses, sehingga saldo kasnya tidak turun.
- **Tombol Transaksi di kartu Kas Kecil tidak punya tombol untuk menambah.** Lewat Entri Jurnal saja.
- **Isi ulang sebesar yang terpakai,** bukan angka bulat. Dengan begitu isi laci selalu kembali ke batasnya.
- **Yang memegang uang dan yang mencatat sebaiknya dua orang.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Uangnya kurang | Bon hilang atau belum diganti | Cari hari itu juga. Bila tidak ketemu, catat sebagai selisih kas dengan persetujuan Manajer Keuangan |
| Saldo di layar lebih besar dari laci | Ada bon yang belum dijurnal, atau dibayar lewat tombol **Bayar** | Jurnalkan bonnya, dan periksa Pembayaran Dalam Proses |
| Tidak ada bon, misalnya parkir | Memang tidak diberi | Tulis di slip pengganti bon, dengan tanda tangan pemakai dan atasannya |
| Karyawan memakai uang sendiri | Bukan uang kas | Pakai [penggantian biaya](/help/FIN-L1-03), bukan kas kecil |

## 7. Checklist Selesai dengan Benar

- [ ] Uang di laci sama dengan saldo **Kas Kecil**.
- [ ] Setiap entri punya foto bonnya.
- [ ] Isi laci sudah kembali ke batasnya.
