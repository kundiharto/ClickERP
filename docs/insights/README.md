# ClickERP Insights

[← Semua dokumen](../README.md)

Insights membaca dokumen yang sedang berjalan, menemukan masalah dan peluang, lalu menyarankan satu tindakan kepada orang yang tepat. Setiap saran menyebut alasannya, data pendukungnya, dan aturan yang memunculkannya.

Untuk pengembang: [Rujukan teknis](TEKNIS.md) · [Audit arsitektur](CLICKERP_INSIGHTS_ARCHITECTURE_AUDIT.md)

## Memakainya sehari-hari

1. Klik ikon lampu di bilah atas untuk melihat yang paling penting, atau buka menu **Insights** untuk daftar lengkapnya.
2. Klik satu rekomendasi. Panel di kanan menjelaskan masalahnya, dampaknya, penyebabnya, dan siapa yang memegangnya.
3. Tekan tombol di kotak **Yang sebaiknya dilakukan**. Dari lampu, tindakan utamanya bisa langsung ditekan.
4. Belum bisa ditangani? **Tunda** 1–14 hari. Tidak relevan? **Abaikan** dan pilih alasannya.

**Dianggap selesai bila** menjelaskan apa yang menutup rekomendasi itu. Rekomendasi tertutup sendiri begitu kondisinya hilang. Riwayatnya tetap ada di tab **Riwayat**.

| Tab | Isi |
|---|---|
| Rekomendasi | Daftar menurut prioritas, dengan saringan cakupan, prioritas, bidang, dan status |
| Prioritas | Papan menurut waktunya: hari ini, dalam 3 hari, minggu ini, bisa dijadwalkan |
| Analitik | Berapa yang ditindaklanjuti dan selesai, proses mana yang mandek, dan aturan mana yang sering diabaikan |
| Riwayat | Rekomendasi yang selesai, diabaikan, atau kedaluwarsa |

### Mengirim pesan dan melihat hasilnya

1. Tekan **Pesan WhatsApp** atau **Pesan email**. Draf WhatsApp mengikuti keadaan dokumennya, misalnya penawaran yang hampir berakhir. Email memakai templat biasa dokumennya; bila tidak ada, isinya Anda tulis sendiri.
2. Ubah bila perlu, lalu tekan **Kirim**. Sebelum itu tidak ada yang keluar.
3. Lihat hasilnya di **Riwayat tindakan**.

| Status | Artinya |
|---|---|
| Menunggu Konfirmasi | Drafnya dibuka, belum dikirim. Tombolnya menjadi **Lanjutkan** |
| Disiapkan | Dicatat sebagai uji coba, tidak dikirim ke pelanggan |
| Antre, Berjalan | Sudah Anda kirim, belum ada kepastian sampai |
| Berhasil | Terkirim ke pelanggan menurut sistem pengirimnya. Email yang hanya sampai ke rekan sendiri tidak dihitung |
| Gagal, Tertahan | Tidak terkirim, beserta alasannya. Rekomendasinya tetap terbuka |

Bila keadaan dokumennya berubah selagi draf terbuka, misalnya fakturnya sudah lunas, pesannya dihentikan dan alasannya ditampilkan. Jalur yang tidak bisa dipakai tidak menjadi tombol; alasannya tertulis di bawahnya.

### Arti label

| Label | Artinya |
|---|---|
| Tanpa label | Fakta yang tercatat di dokumen |
| dugaan | Kesimpulan dari hubungan antardokumen, bisa keliru |
| prediksi | Perkiraan dari pola masa lalu, dengan jumlah contohnya. Bila contohnya kurang, tidak ditampilkan |

### Siapa melihat apa

- Anda selalu melihat rekomendasi yang dikirim kepada Anda.
- Atasan mendapat **Tim saya**, kepala departemen mendapat **Departemen saya**, dan pemegang izin organisasi mendapat **Organisasi**.
- Cakupan yang luas tidak membuka dokumen baru. Rekomendasi orang lain hanya tampil bila Anda memang boleh membaca dokumennya **dan** semua data di dalamnya.
- Hanya penerimanya yang bisa menjalankan tindakan.

Satu masalah bisa memberi saran berbeda. Contohnya inquiry yang terhambat pencarian produk: sales diminta mengabari pelanggan, sedangkan pembelian diminta menyelesaikan pencariannya.

## Membuat aturan sendiri

**Insights ▸ Aturan**, untuk Pengelola Aturan dan Administrator Insights. Tidak perlu menulis kode.

1. Isi nama dan pilih dokumen yang diperiksa. Kalimat dan penerimanya langsung diusulkan.
2. Susun syarat di tab **Syarat**: pilih data, bandingkan, isi nilainya.
3. Klik **Buat Contoh Uji**. Sistem menyiapkan contoh yang harus kena dan yang harus lolos.
4. Klik **Coba pada Data Nyata** untuk melihat dokumen mana yang akan kena. Belum ada yang dikirim.
5. Klik **Aktifkan**.

Perubahan pada aturan aktif baru berlaku setelah diaktifkan lagi, dan menjadi versi baru. Versi lama bisa dipakai kembali dari tab **Riwayat Versi**. Terlalu banyak saran? Klik **Jeda**.

Pengelola hanya bisa mengubah aturan di bidang yang dipegangnya. Pembagiannya diatur Administrator di **Insights ▸ Konfigurasi ▸ Bidang dan Pemilik Proses**. Yang belum memegang bidangnya melihat peringatan di atas formulir sebelum mengisi apa pun, lengkap dengan nama orang yang bisa menunjuknya.

### Aturan bawaan

48 aturan per dokumen sudah aktif dan 3 aturan tugas dijeda, ditambah 59 ringkasan yang sudah ada sebelumnya. Semuanya bisa dijeda. Aturan per dokumen juga bisa diubah, dan pembaruan sistem tidak menimpa ubahan Anda.

| Bidang | Yang diperiksa |
|---|---|
| Penjualan | Inquiry belum diproses, siap tetapi belum ditawarkan, atau terhambat sourcing; balasan pelanggan belum ditanggapi; penawaran 5 hari tanpa jawaban, berakhir dalam 3 hari, atau sudah berakhir; pelanggan waktunya memesan lagi; produk pelengkap; penawaran untuk pelanggan yang menunggak; harga beli yang naik saat penawarannya masih terbuka; barang pesanan yang mundur dari jadwal kirim; prospek 2 hari belum dihubungi; peluang 14 hari tidak bergerak; pesanan yang 2 hari sudah boleh ditagih tetapi belum difakturkan |
| Sourcing dan pemasok | Pencarian produk yang menahan inquiry atau belum ada yang mengerjakan; verifikasi pemasok mandek |
| Produk dan harga | Produk diminta tetapi belum siap dijual; harga hampir berakhir tanpa pengganti; pengecualian harga dan persetujuan yang menunggu lama |
| Pembelian | Permintaan harga 5 hari tanpa jawaban; barang terlambat datang; harga beli janggal; pesanan ke pemasok yang belum disetujui |
| Gudang | Pengiriman lewat jadwal; barang belum cukup untuk pengiriman dalam 3 hari; stok yang perlu dipesan ulang |
| Markom | Konten terancam lewat jadwal; materi terancam terlambat |
| Keuangan | Faktur lewat jatuh tempo yang belum diingatkan 7 hari terakhir; faktur hampir jatuh tempo dari pelanggan yang sering telat; tagihan pemasok yang jatuh tempo dalam 3 hari atau sudah lewat; tagihan yang pembayarannya ditahan |
| Layanan | Tiket sehari tanpa petugas; tiket yang hampir atau sudah melewati target |
| SDM | Cuti hampir mulai tetapi belum diputuskan |
| Proyek dan tugas | Tugas melewati tenggat, tanpa pelaksana, atau lama tertahan tugas lain. Dijeda sejak awal |
| Semua pekerjaan | Pekerjaan yang diperkirakan terlambat |

Prospek dianggap sudah dihubungi bila ada WhatsApp atau email keluar, atau aktivitas yang diselesaikan. Telepon terbaca bila dicatat sebagai aktivitas.

**Ringkasan dan rekomendasi per dokumen.** Ringkasan seperti "3 tiket belum ada petugas" disembunyikan bila semua dokumennya sudah tampil sendiri di daftar Anda. Yang Anda tunda juga dihitung sudah tampil. Angkanya tetap ada di **Analitik**.

## Tindakan yang tersedia

| Tindakan | Yang terjadi |
|---|---|
| Buka dokumen | Membuka dokumennya |
| Buat aktivitas | Membuat pengingat bertenggat di dokumennya |
| Alihkan penanggung jawab | Mengganti penanggung jawab dokumen |
| Minta bantuan atasan | Membuat aktivitas untuk atasan yang boleh membaca dokumennya |
| Siapkan pesan | Membuka draf WhatsApp atau email. **Tidak pernah terkirim sendiri**, dan baru disebut berhasil setelah pengirimnya memastikan |
| Minta persetujuan | Memulai persetujuan dokumen yang sudah diatur gerbangnya |
| Jalankan tombol dokumen | Hanya tombol yang terdaftar. Penawaran terkirim diperpanjang lewat **Buat Revisi**. Konfirmasi pesanan pembelian selalu menunggu persetujuan |

| Tombol dokumen | Yang terjadi |
|---|---|
| Buat Faktur, Catat Pembayaran | Membuka layar resminya. Anda yang menyimpan di sana, dan statusnya **Menunggu Konfirmasi** sampai faktur atau pembayarannya ada |
| Cek Ketersediaan | Memesan stok yang ada untuk pengiriman itu. Bila masih kurang, hasilnya **Gagal** beserta barang yang kurang |
| Buat Permintaan Pembelian | Membuat draf pembelian setelah Anda menjawab pertanyaannya. Hanya untuk pemegang hak manajer stok, misalnya peran Manajer Produksi. Staf mendapat **Buka dokumen** |

Mengesahkan pengiriman tidak ditawarkan, karena jumlah barangnya harus dilihat dulu.

Izin dan kondisinya diperiksa lagi tepat sebelum dijalankan. Bila keadaannya sudah berubah, tindakannya dibatalkan dan Anda diberi tahu.

> **Sebelum memakai tindakan yang perlu persetujuan**, isi atasan di data karyawan, atau penyetuju di kategori **Tindakan Insights** pada Persetujuan ▸ Konfigurasi. Tanpa penyetuju, tindakannya ditolak.

## Peran AI

Penilaian, prioritas, dan tindakan sepenuhnya memakai aturan, jadi Insights berjalan penuh tanpa AI. Bila AI aktif, tombol **Jelaskan dengan AI** merangkai ulang penjelasannya. Jawaban yang memuat angka di luar data pendukung tidak ditampilkan.

## Batasnya

- Dokumen tanpa penanggung jawab, misalnya pesanan tanpa penjual, tidak memunculkan saran untuk pemiliknya. Isi penanggung jawabnya di dokumen itu.
- Email ke prospek perlu kontak yang terhubung. Prospek yang hanya berisi alamat email dihubungi lewat WhatsApp atau aktivitas.
- Jasa yang ditagih menurut hasilnya tidak mencatat tanggal selesai. Lamanya dihitung dari perubahan terakhir baris pesanannya.
- Dokumen operasional dinilai berkala, setiap 2 sampai 24 jam menurut aturannya.
- Lama di suatu tahap dicatat sejak fitur ini terpasang. Untuk dokumen lama, angkanya diberi keterangan perkiraan.
- Perubahan dokumen dinilai lewat antrean, biasanya dalam beberapa menit, bukan seketika.
- Lampu Insights dan kartu di Ringkasan menampilkan hasil terakhir lebih dulu, lalu berganti sendiri setelah hitungan baru selesai.
- Isi percakapan WhatsApp tetap di OmniCRM. Insights hanya melihat apakah pesan terkirim atau dibalas.
- Pengiriman lewat OmniCRM dan server email yang sebenarnya belum diuji. Mulailah dengan mode uji coba.
- Penawaran yang terkirim sebelum ada riwayat revisi tidak punya tanggal kirim. Lamanya dihitung dari kontak terakhir, atau dari tanggal penawarannya.
- Pesan yang tidak ada kabarnya dari OmniCRM selama 7 hari dinyatakan gagal karena tidak pasti. Periksa percakapannya sebelum mengirim lagi.
- Kontak lewat telepon atau aplikasi lain tidak terbaca. Abaikan rekomendasinya dengan alasan "Sudah saya tangani di luar sistem".
- Ringkasan jumlah, seperti faktur lewat jatuh tempo, tetap tampil di samping rekomendasi per dokumennya. Buka ringkasannya untuk melihat daftar dokumennya.
- Satu aturan memeriksa paling banyak 3.000 dokumen berjalan terbaru, dan layar menghitung paling banyak 1.500 rekomendasi teratas. Bila terpotong, layar menyebutkannya.
