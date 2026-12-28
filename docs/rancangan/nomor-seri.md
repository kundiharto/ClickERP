# Rancangan: Pelacakan Nomor Seri

[← Kembali ke daftar isi](../README.md)

## Tujuan

Setiap alat punya nomor yang bisa ditelusuri: kapan dikirim, ke siapa, masih bergaransi atau tidak, dan apa riwayat servisnya. Kapan nomor itu dicatat adalah keputusan perusahaan, jadi semuanya diatur dari menu.

## Yang dipakai ulang

Nomor seri, telusurnya, dan nilai persediaannya memakai mesin stok bawaan (`stock.lot`). Tidak ada catatan stok kedua. Stok lama yang belum bernomor diberi nomor saat pertama kali bernomor di dokumen; jumlah dan nilainya tidak berubah.

## Pilihan yang disediakan

**Kapan nomor diminta**, diatur per jenis operasi di **Inventaris ▸ Konfigurasi ▸ Nomor Seri**:

| Pilihan | Yang terjadi saat divalidasi |
|---|---|
| Tidak diminta | Tidak ada pertanyaan |
| Ditawarkan | Jendela isian muncul, dan boleh dilewati |
| Diminta, boleh dilewati dengan alasan | Yang tanpa nomor wajib diberi alasan |
| Wajib | Tidak bisa selesai tanpa nomor |

Produksi dan perbaikan hanya mengenal **Tidak diminta** dan **Wajib**, karena layarnya mengisi nomor dengan caranya sendiri.

Dua susunan siap pakai: **Saat Dikirim Saja** dan **Sejak Diterima**. Sesudahnya tetap bisa diubah satu per satu.

**Barang apa yang dilacak**, diatur per kategori dan diturunkan ke kategori di bawahnya. Tiap produk boleh berbeda dari kategorinya.

**Kapan mulai.** Bawaannya mati. **Mulai** menyalakan semuanya, dan **Hentikan** membuat aplikasi berhenti meminta nomor tanpa menghapus yang sudah tercatat.

## Alur di gudang

1. Petugas memvalidasi pengiriman. Bila ada nomor yang belum terisi atau belum dicocokkan, jendela **Isi Nomor Seri** muncul untuk seluruh dokumen sekaligus.
2. Nomornya dipindai atau ditempel, satu per baris. Jumlah yang masih kurang terlihat.
3. Bila stoknya sudah bernomor, nomor yang dipilihkan mesin ikut tampil. Petugas mencocokkannya dengan barang yang diambil, dan menggantinya bila berbeda.
4. Yang tidak bernomor diberi alasan bila pilihannya mengizinkan.
5. Validasinya dilanjutkan sendiri. Bila tertahan hal lain, misalnya pemeriksaan mutu, nomor yang sudah diketik tetap tersimpan.

Di layar **Barcode**, nomornya diminta setelah barang dipindai, dengan tombol **Tidak Ada Nomor**.

## Pengaman

- Satu nomor hanya ada di satu tempat. Nomor yang sudah dikirim, berada di gudang lain, atau sudah diambil untuk dokumen lain ditolak, dengan menyebut dokumennya.
- Nomor yang baru disisihkan mesin untuk dokumen lain boleh dipakai. Dokumen lain itu mendapat unit penggantinya.
- Nomor yang tidak dikenal ditolak bila semua stoknya sudah bernomor.
- Produksi, perbaikan, pembuangan, bongkar, dan hitung stok tidak tertahan selama nomornya tidak diminta di sana. Produksi tidak membuat nomor karangan.
- Perusahaan yang belum memulai tidak ikut dimintai nomor, walau produknya dipakai bersama.
- Barang bernomor lot dan barang yang dilacak di luar menu ini tidak disentuh.
- Barang yang dilewati tercatat di laporan **Barang Tanpa Nomor Seri** beserta alasan dan petugasnya.
- Pelacakan tidak bisa dimatikan selama masih ada stok bernomor di gudang.
- Pengaturan hanya bisa diubah Manajer Gudang, dan perubahannya tercatat.

## Kemampuan yang tidak dikerjakan di sini

- Nomor lot dan tanggal kedaluwarsa.
- Kartu alat yang menyatukan tiket, perbaikan, dan kalibrasi.
