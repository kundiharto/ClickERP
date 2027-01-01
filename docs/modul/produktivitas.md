# Produktivitas dan Kolaborasi

Dokumen, tanda tangan, persetujuan, pengetahuan, dan jadwal tim di satu tempat.

[← Kembali ke README](../../README.md) · [Semua dokumen](../README.md) · [Tutorial langkah demi langkah](../../tutorial/README.md)

| Modul | Kegunaan |
|---|---|
| [Proyek & Tugas](../kelola-kerja/README.md) | Pekerjaan Saya yang terisi sendiri dari dokumen, dan tugas titipan yang selesai bersama dokumennya. |
| [Dokumen](#dokumen) | Gudang dokumen perusahaan dengan hak akses dan versi. |
| [Spreadsheet](#spreadsheet) | Spreadsheet yang terhubung langsung ke data ClickERP. |
| [Tanda tangan elektronik](#tanda-tangan-elektronik) | Mengirim dokumen untuk ditandatangani dan melacak statusnya. |
| [Persetujuan](#persetujuan) | Permintaan persetujuan umum dan gerbang persetujuan pada transaksi. |
| [Knowledge](#knowledge) | Basis pengetahuan internal dengan artikel bersarang. |
| [Planning](#planning) | Jadwal shift karyawan dan pemakaian material. |

## Dokumen

`clickerp_documents` — Gudang dokumen perusahaan dengan hak akses dan versi.

**Letak:** Dokumen ▸ Dokumen · Dokumen ▸ Unggah · Dokumen ▸ Minta File

**Cara memakai**

1. Susun folder dan tentukan siapa yang boleh membukanya di tab **Berbagi & Akses**. Isi **Hanya untuk Peran** agar folder dan sub-foldernya hanya terbuka untuk peran itu, atau tambahkan orang tertentu di **Izin**.
2. Klik **Unggah**, atau **Unggah File** di daftar dokumen sebuah rekaman supaya berkasnya tertaut ke sana; berkas dapat dirapikan otomatis ke folder yang namanya disebut di nama berkas.
3. Bagikan, kunci, atau minta berkas dari orang lain.

**Kemampuan**

- Versi, kunci, label, dan sampah
- Tautan berbagi dan halaman portal
- Gabung dan pisah PDF
- Lampiran transaksi otomatis masuk ke folder (Sentralisasi File), juga yang dikirim lewat kotak pesan. Untuk lampiran yang lebih lama dari aturannya, klik **Kumpulkan yang Lama**. Salinannya hanya terbaca oleh orang yang boleh membuka data asalnya, atau yang ditambahkan di **Izin**
- Akses folder hanya bisa diubah oleh pemiliknya, editor di daftar **Izin**, atau Administrator Dokumen. Tautan berbagi folder tidak menyertakan salinan lampiran
- Sejak awal, folder SDM hanya untuk petugas SDM, Keuangan untuk bagian keuangan dan Direktur, dan Legal untuk Direktur

**Batasan saat ini**

- Belum ada peran khusus bagian legal. Tambahkan orangnya di **Izin** folder Legal, atau perannya di **Hanya untuk Peran**.
- Staf Pembelian membuka lampiran tagihan pemasok dari tagihannya, bukan dari folder Keuangan.
- Area seret-lepas di daftar dokumen dan kata sandi pada tautan belum tersedia.

## Spreadsheet

`clickerp_spreadsheet` — Spreadsheet yang terhubung langsung ke data ClickERP.

**Letak:** Dokumen ▸ Spreadsheet Baru

**Cara memakai**

1. Pilih templat atau mulai dari kosong.
2. Klik **Sisipkan Data** untuk menarik daftar atau pivot dari ClickERP.
3. Nyalakan edit bersama bila dikerjakan beberapa orang.

**Kemampuan**

- Simpan otomatis dan versi
- Templat RAB, anggaran, penjualan, stok, dan lainnya
- Bantuan AI untuk membuat lembar dan rumus

**Batasan saat ini**

- Impor XLSX belum tersedia.
- Edit bersama perlu dicoba lebih dulu sebelum diandalkan.

## Tanda tangan elektronik

`clickerp_sign` — Mengirim dokumen untuk ditandatangani dan melacak statusnya.

**Letak:** Sign ▸ Dokumen · Sign ▸ Templat

**Cara memakai**

1. Unggah PDF, lalu klik dan geser bidangnya langsung di atas halamannya.
2. Tentukan penandatangan dan urutannya, lalu klik **Kirim**.
3. Unduh dokumen final dan sertifikat penyelesaiannya.

**Kemampuan**

- Banyak penandatangan berurutan
- Kontak karyawan atau pelanggan masuk ke peran yang bertanda **Untuk Pihak Dokumen**
- Kode OTP lewat email
- Jejak audit berantai hash
- **Hasilnya mengikuti izin data asalnya.** Tanpa memilih folder, perjanjian pelanggan hanya terbaca orang yang boleh membuka pesanannya. Kontrak yang dikirim dari data karyawan masuk folder SDM dan hanya terbaca petugas SDM. Yang dikirim dari Kontak, atau langsung dari Sign, hanya terbaca pengirimnya dan Administrator Sign. Folder yang Anda pilih sendiri memakai izin folder itu, kecuali untuk kontrak karyawan.
- **Hasil dari data karyawan tersimpan sendiri** di Dokumen karyawannya bila templatnya punya **Jenis Dokumen Karyawan**. Tanggal habisnya diisi pengirim lewat satu tugas.
- Banyak dokumen sekaligus. Centang barisnya di daftar penawaran, kontak, karyawan, atau tugas, lalu **Tindakan ▸ Minta Tanda Tangan**. Tiap dokumen mendapat permintaannya sendiri.

**Batasan saat ini**

- **Bukan tanda tangan tersertifikasi PSrE.** Kekuatan pembuktiannya perlu ditelaah untuk tiap jenis dokumen.
- Penyunting letaknya belum dicoba di ponsel sungguhan. Kolom angka persennya tetap ada sebagai cadangan.

## Persetujuan

`clickerp_approvals` — Permintaan persetujuan umum dan gerbang persetujuan pada transaksi.

**Letak:** Persetujuan ▸ Persetujuan Saya · Persetujuan ▸ Manajer ▸ Persetujuan untuk Ditinjau · Persetujuan ▸ Konfigurasi ▸ Gerbang Persetujuan

**Cara memakai**

1. Pilih kategori, isi data, lalu klik **Kirim**.
2. Penyetuju membuka daftar tinjauan, lalu **Setujui** atau **Tolak**. Angkanya kurang pas? Ubah langsung di permintaannya, lalu klik **Setujui dengan Perubahan**. Saat menolak, ia memilih atau menulis alasannya. Alasan itu dikirim ke pemohon, dan tampil di permintaan serta riwayat dokumennya.
3. Berhalangan beberapa hari? Tunjuk rekan di **Persetujuan Saya ▸ Pengganti Penyetuju**, atau pilih di formulir cuti. Permintaan diteruskan selama tanggal itu, lalu kembali sendiri. Untuk satu permintaan saja, klik **Delegasikan**. Nama Anda tetap tercatat.
   Bila pengajunya sendiri penyetuju, permintaannya beralih ke atasannya menurut data karyawan. Atasan yang akunnya tidak aktif dilewati ke atasan berikutnya. Bila tidak punya atasan, ia memutuskan sendiri dan riwayatnya mencatat itu.
   Penyetuju yang akunnya sudah nonaktif juga digantikan atasannya, termasuk pada permintaan yang sedang menunggu. Bila tidak ada penggantinya, permintaan baru ditolak dengan nama yang harus diganti.
   Kategori yang mewajibkan persetujuan atasan menolak pengiriman bila atasan pengajunya belum diisi. Pimpinan yang memang tidak punya atasan tetap bisa mengirim.
4. Administrator dapat memasang gerbang agar transaksi tertentu menunggu persetujuan. **Nominal Minimum** diisi dalam mata uang perusahaan; transaksi mata uang asing dikonversi dulu dengan kurs tanggalnya, dan yang belum punya kurs selalu perlu persetujuan.
5. Pada transaksi yang bergerbang, klik **Minta Persetujuan** di formulirnya. Statusnya tampil di bilah atas.
   Persetujuan gugur bila sesudahnya totalnya naik, atau kontak, mata uang, atau isinya berganti. Klik **Minta Persetujuan** lagi supaya dinilai ulang. Nilai yang turun dan catatan yang diubah tidak membatalkannya.
   Order pembelian yang sudah dikonfirmasi juga dijaga: kenaikan yang melewati batas atau nilai yang disetujui, dan barang baru di order sebesar itu, ditolak saat disimpan. Klik **Ajukan Kenaikan**, isi nilai tertinggi dan alasannya, lalu ubah ordernya setelah disetujui.
   Supaya satu pembelian tidak dipecah menjadi beberapa order kecil, isi **Gabungkan (hari)** di gerbang Order Pembelian. Order ke pemasok yang sama yang dikonfirmasi dalam sekian hari dijumlahkan, dan bila mencapai batas, order berikutnya menunggu persetujuan dengan menyebut order lainnya. Order yang sudah dilihat penyetuju, sendiri atau disebut di permintaan lain, tidak dihitung lagi kecuali nilainya dinaikkan. 0 berarti tiap order dinilai sendiri.
6. Untuk beberapa pembelian, batch pembayaran, batch gaji, atau ECO sekaligus, centang barisnya di daftar, lalu **Tindakan ▸ Minta Persetujuan**. Baris yang dilewati disebutkan beserta alasannya.

**Kemampuan**

- Penyetuju wajib dan jumlah minimum
- Penyetuju bersamaan atau berurutan, menurut kategorinya
- Sembilan kategori siap pakai
- Pengaju boleh menambah penyetuju sebelum mengirim, tetapi tidak dirinya sendiri. Penyetuju dari kategori yang terhapus ditambahkan kembali saat dikirim, dan tercatat di riwayatnya
- [Setujui dengan Perubahan](#setujui-dengan-perubahan): penyetuju membetulkan angkanya tanpa menolak dan menunggu diajukan ulang
- Setelah dikirim, pemohon tidak bisa mengubah isi dan baris produknya. Untuk memperbaikinya, klik **Batalkan**, lalu **Kembali ke Draft**, dan kirim lagi
- Setelah dikirim, daftar penyetuju hanya berubah lewat **Delegasikan**. Pada permintaan dari transaksi, isi dan daftarnya selalu mengikuti transaksinya
- Permintaan penawaran pembelian dibuat otomatis
- Perubahan batas gerbang, status aktifnya, dan daftar penyetuju tercatat di riwayat **Kategori Persetujuan** beserta pengubahnya, dan para penyetujunya dikabari

### Setujui dengan Perubahan

Penyetuju mengganti angka atau jenisnya di permintaan yang sedang ia putuskan, lalu menyetujui. Yang diminta tetap terbaca di sebelahnya, dokumennya ikut berubah, dan pemohon dikabari apa yang berubah.

| Jenis | Yang bisa diubah penyetuju |
|---|---|
| Permintaan umum | Nominal, jumlah, tanggal, periode, lokasi, barang dan jumlahnya, isian tambahan |
| Order pembelian | Jumlah tiap barang, barang yang dikeluarkan (jumlah 0), harga satuan, tanggal tiba |
| Ajukan Kenaikan | Nilai tertingginya |
| Pengembalian dana | Nominal |
| Pembayaran | Nominal, sehingga tagihannya terbayar sebagian |
| Batch pembayaran | Pembayaran yang ditunda |
| Kasbon, koreksi absen, tambahan orang, cuti, lembur, pengeluaran | Lihat [SDM](sdm.md#setujui-dengan-perubahan) |
| Diskon, syarat khusus, harga khusus Inquiry, PJ pelanggan, PJ proyek, koreksi kinerja | Di layar pengajuannya sendiri, kolom **Disetujui** atau **Ditetapkan** |

- **Aturannya per kategori**, di tab **Approver** pada Kategori Persetujuan. **Penyetuju Boleh Mengubah**: tidak, hanya mengurangi atau mengganti jenis (bawaan), atau juga menambah. Kenaikan wajib beralasan.
- **Setelah Diubah**: langsung berlaku (bawaan), atau menunggu pemohon mengklik **Terima Perubahan**.
- **Beberapa penyetuju:** nilai yang turun tidak membatalkan persetujuan sebelumnya. Bila sesudahnya nilainya naik atau jenisnya berganti, yang sudah menyetujui ditanya lagi.
- **Tidak pernah bisa diubah dari persetujuan:** pemasok, penerima uang, rekening, mata uang, dan kategorinya.
- Dokumen yang diubah orang lain selagi menunggu tidak ditimpa; penyetuju diberi tahu supaya diajukan ulang.
- Harga yang diturunkan berlaku sebagai batas. Bila pemasok tidak setuju dan harganya dikembalikan, persetujuannya gugur.
- Semua perubahan terkumpul di **Persetujuan ▸ Pelaporan ▸ Perubahan Penyetuju**.
- Jurnal manual, nota kredit, penghapusan piutang, gaji, hak akhir, masa PPN, dan pengecualian tagihan tetap hanya disetujui atau ditolak: penyetuju yang menulis angkanya sendiri berarti tidak ada orang kedua yang memeriksa.

**Batasan saat ini**

- Permintaan dari transaksi yang dikirim sebelum pembaruan ini tetap bisa disetujui atau ditolak, tetapi belum punya kolom Disetujui.
- Pembayaran dengan selisih yang dihapus hanya disetujui atau ditolak, karena jurnalnya sudah terbentuk.
- Gerbang persetujuan nonaktif sampai diatur.
- Pemasok dan mata uang order pembelian yang sudah dikonfirmasi dan nilainya di atas batas tidak bisa diganti. Batalkan ordernya, lalu buat yang baru.
- Order pembelian di atas batas yang disetujui sebelum 26 Desember 2026 perlu diajukan lagi bila nilainya dinaikkan.
- Permintaan yang dibuat sebelum pembaruan 26 Desember 2026 tidak punya catatan isi, jadi perubahannya tidak terdeteksi.

## Knowledge

`clickerp_knowledge` — Basis pengetahuan internal dengan artikel bersarang.

**Letak:** Knowledge ▸ Artikel · Knowledge ▸ Templat

**Cara memakai**

1. Buat artikel, atau pakai templat.
2. Susun artikel anak dan atur siapa yang boleh membaca atau menyunting.
3. Simpan versi penting; bagikan ke web bila perlu.

**Kemampuan**

- Hak akses per artikel
- Artikel dari templat SOP hanya bisa diubah pemilik dan anggota yang ditunjuk; karyawan lain membaca saja
- Akses bawaan artikel baru diatur administrator di **Knowledge ▸ Pengaturan**
- Riwayat versi
- Favorit, templat, dan berbagi web

**Batasan saat ini**

- Pencarian masih berdasarkan kata pada judul dan isi.
- SOP yang dibuat sebelum 28 Desember 2026 tidak berubah sendiri. Pemiliknya mengganti **Akses Umum** menjadi **Bisa Membaca**.

## Planning

`clickerp_planning` — Jadwal shift karyawan dan pemakaian material.

**Letak:** Planning ▸ Jadwal

**Cara memakai**

1. Siapkan peran dan templat shift.
2. Susun jadwal sendiri atau klik **Rencana Otomatis**.
3. Klik **Terbitkan & Kirim** agar karyawan melihat jadwalnya. Shift yang jatuh pada cuti disebut dulu, dan bisa langsung dijadikan shift terbuka.
4. Bila shift berubah setelah terbit, klik **Kabarkan Perubahan**.

**Kemampuan**

- Bentrok jadwal dicegah
- Shift terbuka, tukar, dan lepas shift
- Pengulangan jadwal, beserta daftar tanggal yang dilewati karena bentrok
- Perubahan setelah terbit ditandai lonceng, dan emailnya hanya dikirim ke orang yang terdampak. Yang diganti dan penggantinya sama-sama dikabari

**Batasan saat ini**

- Menghapus shift yang sudah terbit tidak mengabari orangnya. Jadikan shift terbuka dulu, lalu kabarkan.
- Jadwal dari pesanan penjualan dan halaman portal karyawan belum tersedia.
