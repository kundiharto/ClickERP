# Aturan Hitungan Penggajian

Dari mana setiap angka slip berasal, siapa yang memeriksanya, dan apa yang belum dipastikan.

[← Kembali ke dokumen](../README.md) · [Panduan pemakaian](../modul/sdm.md#kendali-penggajian) · [Arsitektur](ARCHITECTURE.md)

## Tarif pemerintah belum boleh dianggap benar

Tarif di **Payroll ▸ Konfigurasi ▸ Gaji ▸ Pemeriksaan Tarif** adalah nilai awal untuk mencoba. Setiap nilai menunggu Manajer Keuangan mencocokkannya dengan sumber resmi dan mengisi nomor peraturannya.

| Parameter | Dipakai untuk |
|---|---|
| `id_ter`, `id_ter_category` | PPh 21 bulanan |
| `id_pph_pasal17`, `id_ptkp`, `id_biaya_jabatan`, `id_npwp_surcharge` | PPh 21 setahun |
| `id_bpjs_kes` | BPJS Kesehatan dan batas upahnya |
| `id_bpjs_jht`, `id_bpjs_jp`, `id_bpjs_jkk`, `id_bpjs_jkm` | BPJS Ketenagakerjaan dan batas upahnya |

- Nilai bertanggal. Slip memakai nilai yang berlaku pada periodenya.
- Mengubah nilai menghapus tanda periksanya. Yang mengubah tidak bisa memeriksa sendiri.
- Selama ada nilai yang belum diperiksa, slip tetap bisa dihitung sebagai simulasi, tetapi tidak bisa dikunci. Batas ini berlaku setelah **Gaji Diperiksa Orang Lain Sebelum Dikunci** dinyalakan.

**Jangan menjalankan gaji sungguhan sebelum semua nilai di atas diperiksa.**

## Urutan sampai gaji dibayar

`Draf → Dihitung → Diperiksa → Disetujui → Terkunci → Dibayar`

- Penyiap tidak bisa menyetujui. Kebijakan bisa meminta orang ketiga untuk mengunci.
- Mengubah angka setelah dikirim mengembalikan slip ke penyiapnya.
- Yang terkunci tidak berubah. Koreksinya dibuat sebagai slip pembalik dan slip baru.
- Saat dikunci, tarif, data karyawan, kehadiran, dan hasilnya disimpan di **Potret Gaji**.

## Tiga cara menanggung PPh 21

| Cara | Akibatnya |
|---|---|
| Dipotong dari gaji | Gaji bersih berkurang sebesar pajak |
| Ditanggung perusahaan | Gaji bersih tidak berkurang; pajaknya menjadi biaya perusahaan |
| Tunjangan pajak (gross up) | Ada tunjangan sebesar pajaknya, dan tunjangan itu ikut dipajaki |

Diisi per karyawan di kontraknya. Rumus pajaknya sama untuk ketiganya.

## Komisi

| Aturan | Hitungannya |
|---|---|
| Kapan diakui | Saat fakturnya lunas. Penawaran, pesanan, dan piutang tidak dihitung |
| Dasar uang diterima | Nilai faktur sebelum pajak × bagian yang benar-benar diterima sebagai uang |
| Dasar margin | Margin faktur dari angka yang sama dengan Laporan Penjualan |
| Modal belum diketahui | Ditahan, bukan dianggap nol. Manajer Keuangan mengisi dan memastikannya |
| Bertingkat | Dari jumlah dasar satu orang sebulan, per bagian atau sekaligus |
| Masuk atau keluar di tengah bulan | Batas tingkatnya mengecil sebanding harinya |
| Dibagi beberapa orang | Jumlahnya harus 100% |
| Retur setelah dibayar | Ditarik kembali sebanding nilainya di bulan berikutnya |
| Hasilnya minus | Tidak memotong gaji pokok; dibawa ke komisi bulan berikutnya |

Satu faktur, satu orang, dan satu jenis hanya bisa tercatat sekali. Batas ini dijaga database, bukan hanya layar.

## Kasbon

- Kasbon baru berstatus dibayar setelah pembayarannya terposting.
- Cicilannya dipotong lewat slip, dan sisanya dihitung dari slip yang benar-benar divalidasi.
- Piutang kasbon berkurang lewat jurnal gaji hanya bila struktur gajinya memang dijurnal.

## Jurnal

Jurnal gaji dibuat oleh modul Payroll. Tidak ada jurnal bila akunnya belum lengkap, perusahaannya berbeda, atau gajinya belum disetujui. Debit dan kredit harus sama. Yang sudah terposting dibalik, bukan diubah.

## Menunggu keputusan orang

- **PPh 21 karyawan yang masuk di tengah tahun.** Rumusnya menunggu konsultan pajak dan tidak diubah.
- **Pajak yang ditanggung perusahaan.** Tanyakan ke konsultan apakah diperlakukan sebagai natura.
- **Semua tarif di tabel pertama.**
