# Produk dan Kategori yang Ganda

[← Kembali ke daftar dokumen](README.md)

Modul: `clickerp_product_dedupe`. Menu: **Penjualan ▸ Produk ▸ Produk Ganda**. Untuk pemegang peran **Manajer Duplikat Produk** (Administrator otomatis memilikinya).

## Menemukan

Klik **Pindai Sekarang**, atau tunggu pemindaian harian. Kolom **Yang Sama** menulis alasannya:

| Alasan | Contoh |
|---|---|
| Nomor part sama | `AB-1234` dan `ab 1234`, kecuali mereknya berbeda |
| Merek dan model sama | `TSI 9565-P` dan `tsi 9565P` |
| Kode sama | `ALT-01` dan `alt-01` |
| Nama sama | beda huruf besar, spasi, tanda hubung, atau urutan kata |
| Nama hampir sama | salah ketik satu atau dua huruf pada kata yang panjang |

Nama yang angkanya berbeda (`Kabel 10 m` dan `Kabel 15 m`) tidak dianggap sama. Kategori yang bernama sama di bawah dua induk berbeda juga tidak.

Pasangan yang memang berbeda ditandai **Bukan Duplikat** dan tidak muncul lagi. Pasangan yang datanya sudah diperbaiki keluar sendiri dari daftar.

## Menggabungkan

Klik **Bandingkan & Gabung**, pilih yang dipertahankan, lalu klik **Gabungkan**. Bisa juga dari daftar Produk atau Kategori: pilih dua baris, lalu **Tindakan ▸ Gabungkan (Aman)**.

| Pindah ke produk yang dipertahankan | Tetap di produk lama |
|---|---|
| Penawaran, permintaan harga, dan faktur yang masih draf (harga dan tulisannya tidak berubah) | Pesanan yang sudah dikonfirmasi |
| Harga pemasok, daftar harga, resep produksi, aturan stok, dokumen, spesifikasi, kemampuan | Faktur dan jurnal yang sudah diposting |
| Sisa stok, di lokasi dan lot yang sama, dengan **nilai persediaan yang sama** | Pergerakan stok yang sudah selesai |
| Isian yang kosong, misalnya barcode dan nomor part | Harga yang padanannya sudah ada di produk yang dipertahankan |

Produk lama **diarsipkan, tidak dihapus**, dan menunjuk ke penggantinya. Laporan lama tetap memakai nama lamanya. Siapa yang menggabungkan, kapan, dan apa saja yang pindah tersimpan di **Jejak Penggabungan** dan di riwayat kedua produk.

Pada kategori, produk, subkategori, aturan, dan baris siap isi ikut pindah. Nama dan sinonim lama ditambahkan ke kategori yang dipertahankan, jadi pencarian dengan nama lama tetap menemukannya.

**Penggabungan tidak bisa dibatalkan dengan satu tombol.** Periksa perbandingannya sebelum mengklik **Gabungkan**.

## Yang ditahan

Layarnya menyebutkan sebabnya dan apa yang harus diselesaikan:

- produk lama masih dipakai pengiriman, penerimaan, produksi, atau langganan yang berjalan;
- jenis, satuan, atau pelacakan lotnya berbeda;
- salah satunya memakai varian;
- ada stok minus, atau stok yang dinilai per lot;
- salah satunya sedang diblokir karena keselamatan;
- untuk kategori: metode biaya, cara penilaian, atau akunnya berbeda.

## Cara nilai stok dijaga

Sistem membuat dua penyesuaian stok: keluar dari produk lama, lalu masuk ke produk yang dipertahankan dengan nilai yang persis sama. Pada metode biaya standar, harga pokok produk yang dipertahankan dirata-rata menurut jumlah stoknya, karena nilai stoknya dihitung dari harga pokok itu. Setelah itu nilai kedua produk dihitung ulang. Bila totalnya berubah, seluruh penggabungan dibatalkan.

## Batasan

- Belum diuji pada data perusahaan sungguhan yang besar.
- Dua data sekali gabung. Tiga produk yang sama digabung dua kali.
- Modul ini menemukan dan membereskan yang sudah ganda. Yang mencegah produk ganda saat dibuat adalah pemeriksaan nomor part, merek, model, dan kode di formulir produk.
