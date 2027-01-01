# Sumber Daya Manusia

Data karyawan, absensi, cuti, penggajian, penilaian, dan kinerja kerja. Data pribadi dan gaji hanya terlihat oleh yang berhak.

[← Kembali ke README](../../README.md) · [Semua dokumen](../README.md) · [Tutorial langkah demi langkah](../../tutorial/README.md)

| Modul | Kegunaan |
|---|---|
| [SDM Terpadu](#sdm-terpadu) | Data pribadi, dokumen, aset, masuk dan keluar kerja, serta Kepegawaian Saya. |
| [Waktu Kerja](#waktu-kerja) | Mesin absen, koreksi absen, libur, hak cuti, dan pengganti selama cuti. |
| [Payroll](#payroll) | Struktur gaji, slip gaji, pay run, dan jurnal. |
| [Kebijakan Penggajian](#kebijakan-penggajian) | Aturan perusahaan untuk lembur, terlambat, tidak hadir, uang harian, dan kirim slip. |
| [Kendali Penggajian](#kendali-penggajian) | Pemeriksaan dua orang, kejanggalan, penjelasan slip, kasbon, dan batas pengeluaran. |
| [Rekap Setoran](#rekap-setoran) | BPJS dan PPh 21 yang harus disetor, dengan tenggat dan statusnya. |
| [Komisi Penjualan](#komisi-penjualan) | Komisi dari faktur yang sudah lunas, sampai masuk ke slip gaji. |
| [Payroll Indonesia](#payroll-indonesia) | BPJS, PPh 21, dan THR di atas Payroll. |
| [Penilaian kinerja](#penilaian-kinerja) | Siklus penilaian, sasaran, dan umpan balik 360°. |
| [Kinerja Kerja](#kinerja-kerja) | SLA, nilai kinerja, beban kerja, dan hambatan proses. |
| [Pengembangan Karyawan](#pengembangan-karyawan) | Penilaian berbobot, radar beban, peta keahlian, pelatihan, dan tambahan orang. |
| [Perekrutan Terarah](#perekrutan-terarah) | Lembar wawancara, penawaran, dan pelamar yang diterima langsung menjadi karyawan. |
| [Wawasan SDM](#wawasan-sdm) | Survei tanpa nama, simulasi tim, dan lima hal terpenting tiap minggu. |

## SDM Terpadu

`clickerp_hcm` — Dari hari pertama sampai hari terakhir, di atas data karyawan yang sudah Anda punya.

**Letak:** Kepegawaian Saya · Karyawan ▸ Masuk dan Keluar · Karyawan ▸ Berkas dan Aset · Karyawan ▸ Konfigurasi ▸ Kebijakan SDM

**Mulai dari aturannya**

Buka **Karyawan ▸ Konfigurasi ▸ Panduan Pengaturan**. Anda dipandu satu langkah satu keputusan, dan setiap langkah sudah terisi nilai yang wajar. Mengubah satu hal saja? Buka **Kebijakan SDM**. Setiap perusahaan punya aturannya sendiri, dan setiap perubahan tercatat.

| Bagian | Yang diatur |
|---|---|
| Data pribadi | Siapa yang boleh membuka NIK, alamat, HP, dan rekening lengkap · perlu alasan atau tidak |
| Rekening | Siapa yang menyetujui perubahan rekening gaji |
| Dokumen | Berapa hari sebelum habis diingatkan · siapa yang membuka dokumen medis |
| Masuk kerja | Langkah karyawan baru dan siapa yang mengerjakannya |
| Absensi dan cuti | Lihat [Waktu Kerja](#waktu-kerja) |
| Keluar kerja | Pekerjaan yang harus dialihkan · barang yang belum kembali |

**Untuk setiap karyawan: Kepegawaian Saya**

Satu layar untuk absensi, jadwal shift, saldo cuti, lembur, slip gaji, dokumen, barang kantor, dan kegiatan milik sendiri, lengkap dengan tombol pengajuannya. Atasan juga melihat apa yang menunggu keputusannya. Data yang belum ada ditulis belum ada, bukan nol.

**Karyawan baru sampai siap digaji**

Yang masih kosong disebut di atas data karyawannya. Klik **Lengkapi**: atasan, kontrak, gaji, pajak, dan rekeningnya diisi dari satu jendela.

- **Atasannya diusulkan** dari kepala departemen, dan tanggal kontraknya dari tanggal mulai kerja.
- **Staf SDM tidak melihat gajinya.** Bagian itu menjadi tugas Manajer SDM saat jendelanya disimpan.
- **Diingatkan seminggu sebelum mulai bekerja.** Tugasnya hilang sendiri begitu lengkap. Jumlah harinya diatur di Kebijakan SDM, dan pengingatnya bisa dimatikan.
- **Akunnya diminta dari langkah Siapkan akun masuk.** Permintaannya masuk ke tugas administrator. Penerimanya diatur di **Kebijakan SDM**, tab **Masuk Kerja**.
- **Batal bergabung?** Klik **Batalkan** di daftar masuk kerjanya. Bila hari pertamanya belum tiba, tanggal kontraknya dikosongkan supaya tidak ikut digaji.
- Semua yang belum siap ada di saringan **Belum Siap Digaji** pada daftar Karyawan.

**Pengingat kontrak dan dokumen**

- Dikirim 60, 30, dan 7 hari sebelum habis. Harinya diatur di **Kebijakan SDM**, tab **Dokumen dan Kontrak**.
- Penerimanya **Penerima Pengingat**. Bila kosong, penanggung jawab SDM di data karyawannya. Bila akunnya tidak aktif atau akun sistem, Manajer SDM.
- **Yang Sekarang Menerima** di layar yang sama menyebutkan orangnya.

**Data pribadi**

- NIK, NPWP, nomor BPJS, alamat, HP, dan email pribadi tampil tersamar. Klik ikon mata untuk membukanya; siapa, kapan, dan alasannya tercatat di **Jejak Akses**, termasuk saat diekspor.
- **Supaya datanya juga bersandi di database,** isi `HCM_ENCRYPTION_KEY` di `.env`, lalu Administrator menekan **Aktifkan Sandi** di Kebijakan SDM. Simpan salinan kuncinya: tanpa kunci itu datanya tidak bisa dibaca lagi.
- Rekening gaji baru dipakai setelah disetujui orang lain, tidak pernah oleh pengajunya sendiri.

**Dokumen dan barang kantor**

- Dokumen baru menggantikan yang lama tanpa menghapusnya. Yang hampir habis masa berlakunya diingatkan sendiri.
- Penyerahan dan pengembalian barang tercatat dengan kondisinya. Satu barang hanya dipegang satu orang.

**Keluar kerja**

1. Klik **Proses Keluar** di data karyawannya, lalu isi alasan dan hari terakhirnya. **Akhir Kerja Sama** di menu tiga titik membuka halaman yang sama.
2. Periksa yang ditinggalkan: bawahan, kegiatan, pelanggan, prospek, penawaran, pesanan, langganan, faktur, pemasok, pembelian, persetujuan, pertemuan, janji temu, produksi, mutu, tiket, proyek, dan tugas.
3. Pilih penerimanya, satu untuk semua atau berbeda per baris. Klik **Alihkan** hanya untuk yang harus berpindah hari ini.
4. Jadwalkan. Pada hari terakhir, sisanya dan yang baru masuk berpindah sendiri, lalu akunnya berakhir. Semua yang sudah selesai tetap atas namanya.

- **Penerimanya mendapat satu tugas** berisi jumlah dan yang harus didahulukan, bukan satu email per dokumen.
- **Yang tidak bisa berpindah disebut sebabnya** dan menjadi tugas HR. Baris yang ditandai **Dibiarkan** tidak disentuh.
- **Terlanjur diarsipkan?** Buka datanya, lalu klik **Serah Terima Susulan**. HR juga diingatkan di Insights bila akun nonaktif masih memegang pelanggan, penawaran, atau faktur.
- **Mengarsipkan akun langsung** meneruskan kegiatan, persetujuan yang menunggu, dan bawahannya ke atasannya. Bila tidak punya atasan, kegiatannya hilang seperti sebelumnya.
- Perpindahan otomatis bisa dimatikan di **Kebijakan SDM** lewat **Alihkan Sisanya pada Hari Terakhir**.

Barang yang belum kembali menahan penyelesaian berkasnya, bukan penutupan akunnya.

**Batasan saat ini**

- Data bersandi tidak bisa dicari menurut isinya, misalnya mencari karyawan dari NIK.
- Nomor rekening dan status PTKP belum bersandi di database; keduanya dijaga lewat hak akses.
- Percakapan WhatsApp milik karyawan yang keluar dialihkan di OmniCRM, dan otomasi Studio miliknya dibuat ulang oleh penggantinya.
- **Baru diuji dengan data contoh.** Coba aktifkan sandi di salinan database dulu.

## Waktu Kerja

`clickerp_hcm_time` — Absensi dan cuti yang rapi tanpa mengetik ulang.

**Letak:** Absensi ▸ Koreksi Absensi · Absensi ▸ Manajemen ▸ Masalah Absensi dan Impor Mesin Absen · Cuti ▸ Konfigurasi ▸ Isi Hari Libur · Karyawan ▸ Konfigurasi ▸ Kebijakan SDM

**Mesin absen**

1. Isi kode mesin di **Nomor Badge** karyawan; Kode Karyawan juga dikenali.
2. Unggah CSV-nya di **Impor Mesin Absen**. Kolomnya dikenali dari judulnya.
3. Lihat hasil pemeriksaannya, lalu klik **Masukkan ke Absensi**.

Berkas yang sama boleh diunggah lagi: yang sudah ada dilewati. Absen yang dicatat orang tidak ditimpa, dan hari yang sudah masuk slip gaji tidak berubah.

**Absen dari Kepegawaian Saya**

Kartu **Absensi** punya tombol **Absen Masuk** dan **Absen Keluar**, bila perusahaannya mengizinkan absen dari aplikasi. Lokasi dan foto mengikuti aturan yang sama dengan bilah atas. Bila sudah absen dari kios, tombolnya tidak membalik absen itu.

**Jadwal Saya**

Kartu di Kepegawaian Saya menampilkan shift tujuh hari ke depan dan shift terbuka yang cocok dengan perannya, dengan tombol **Saya Ambil** dan **Minta Tukar**. Karyawan tidak perlu akses Planning, dan nama rekannya tidak disebut. Kartunya hilang bila tidak ada shift.

**Koreksi dan masalah absensi**

- Karyawan mengajukan jam yang benar, atasannya memutuskan, dan absensinya dibetulkan sendiri. Jam sebelumnya tetap tersimpan.
- Bawaannya, karyawan tidak bisa mengubah jam absennya langsung. Bisa dimatikan di Kebijakan SDM.
- Lupa absen keluar, absen berulang, absen saat cuti, dan terlambat berulang muncul di **Masalah Absensi** setiap pagi, lalu hilang sendiri setelah beres.

**Absen lewat tablet (Mode Kios)**

Nama, jabatan, dan jamnya terbaca dari jarak satu meter, apa pun warna situs web perusahaan. Tiap orang ditandai **Sudah masuk** atau **Belum masuk**. Bila nama bisa dipilih tanpa PIN, atau ada karyawan yang belum punya PIN, Pengaturan Absensi mengingatkannya. PIN tetap harus dinyalakan sendiri.

**Lokasi saat absen** mati secara bawaan. Bila dinyalakan, lokasi dicatat hanya saat tombol absen ditekan dan hanya setelah karyawannya mengizinkan. Izinnya bisa ditarik kapan saja.

**Libur dan cuti**

- Tempel daftar libur dari surat keputusannya di **Isi Hari Libur**. Cuti bersama bisa menjadi libur, memotong cuti tahunan, atau tetap masuk.
- Hak cuti tahunan dan sisa tahun lalu diberikan sekali klik atau otomatis. Satu orang tidak mungkin mendapat dua kali.
- Penyetuju diberi tahu bila terlalu banyak anggota tim yang cuti pada hari yang sama.
- **Ajukan Cuti** hanya menawarkan jenis yang memang cuti, dan yang paling sering dipakai tampil lebih dulu. Jenis penggajian seperti lembur disembunyikan. Pilihannya diatur di **Kebijakan SDM ▸ Cuti ▸ Atur Jenis Cuti yang Bisa Diajukan**.
- Berkas yang wajib, misalnya surat dokter, boleh menyusul. Karyawan diingatkan di **Pekerjaan Saya**, dan bagian SDM setelah batas harinya lewat (bawaan 3 hari). Kalimatnya tidak menyebut jenis cutinya.

**Pengganti selama cuti**

Penyetuju memilih penggantinya saat mengajukan cuti; bila kosong, atasannya. Permintaan yang menunggu berpindah ke pengganti, lalu kembali setelah ia masuk. Semua keputusan mencatat siapa yang mewakili siapa. Berlaku untuk semua persetujuan, cuti, lembur, dan koreksi absen. Di luar cuti, isi sendiri di **Persetujuan ▸ Persetujuan Saya ▸ Pengganti Saya**.

**Batasan saat ini**

- Lokasi datang dari perangkat karyawan, jadi bisa dipalsukan. Pakai sebagai petunjuk, bukan bukti tunggal.
- Belum tersambung langsung ke mesin absen; datanya lewat CSV.
- Belum dicoba dengan berkas dari mesin sungguhan. Coba satu hari dulu, lalu bandingkan.
- Jenis cuti yang ditambahkan belakangan selalu tampil sampai Manajer SDM mematikannya.
- Daftar libur nasional tidak terisi sendiri, karena keputusannya terbit setiap tahun.

### Setujui dengan Perubahan

Atasan atau penyetuju membetulkan angkanya, lalu menyetujui, tanpa menolak dan menunggu diajukan ulang. Yang diminta tetap tercatat, dan karyawannya dikabari apa yang berubah.

| Pengajuan | Yang bisa diubah penyetuju | Setelah diubah |
|---|---|---|
| Cuti | Jenis dan tanggalnya | **Menunggu karyawan** mengklik **Terima Perubahan** |
| Lembur | Tanggal dan jamnya | Langsung berlaku |
| Koreksi absen | Jam masuk dan keluar, tanpa memperpanjang lamanya | Langsung berlaku |
| Kasbon | Jumlah, lama cicilan, dan bulan mulai dipotong | Langsung berlaku |
| Pengeluaran | Kategori, nilai, dan tanggalnya | Langsung berlaku |
| Tambahan orang | Jumlah orang, jabatan, biaya, dan tanggal mulai | Langsung berlaku |

- Siapa yang menunggu karyawannya dulu diatur di **Kebijakan SDM**, per jenis pengajuan. Cuti menunggu sejak awal, karena tanggal yang digeser bisa jadi tidak cocok lagi bagi karyawannya.
- **Penyetuju Boleh Mengubah** di tab **Absensi** berlaku untuk koreksi absen, kasbon, dan tambahan orang: tidak, hanya mengurangi (bawaan), atau juga menambah dengan alasan. Cuti, lembur, dan pengeluaran sejak dulu bebas dibetulkan penyetujunya; yang baru adalah catatan dan kabarnya.
- Batas kasbon, sisa cuti, dan hari yang sudah masuk slip gaji diperiksa lagi dengan angka barunya.
- Yang dibetulkan pemohonnya sendiri sebelum diputuskan tidak dihitung sebagai perubahan penyetuju.

## Payroll

`clickerp_payroll` — Struktur gaji, slip gaji, pay run, dan jurnal.

**Letak:** Payroll ▸ Slip Gaji ▸ Pay Run · Payroll ▸ Konfigurasi ▸ Gaji

**Cara memakai**

1. Lengkapi kontrak dan struktur gaji karyawan.
2. Mulai pay run untuk satu periode; slip dihitung dari jadwal kerja, libur, dan cuti.
3. Tinjau, validasi, lalu klik **Bayar**. Mode **Manual** hanya mencatat pembayaran; mode **File Transfer Bank (CSV)** juga membuat daftar rekening dan jumlahnya.

**Pay Run Baru** menyebut siapa yang tidak akan dibuatkan slip, yang slipnya akan nol, dan yang belum punya rekening pada periode itu. Klik **Lihat dan Lengkapi** untuk membereskannya sebelum dihitung.

Karyawan tanpa rekening tidak masuk file transfer dan slipnya tetap **Divalidasi**. Isi rekeningnya, lalu klik **Bayar** lagi. Bila **Sertakan yang Belum Memiliki Rekening** dicentang, namanya masuk file dengan nomor rekening kosong dan slipnya ditandai **Dibayar**.

**Sebulan satu slip**

- **Pay Run Baru** menyebut pay run yang sudah ada untuk periode itu dan tombol untuk membukanya. Hanya karyawan yang belum punya slip yang dibuatkan.
- Memang perlu slip kedua? Centang **Tetap Buat Slip Tambahan** dan tulis alasannya. Alasannya tersimpan di pay run itu.

**Slip yang perlu dikoreksi**

- **Ditandai sendiri** bila cuti, gaji, atau penyesuaiannya berubah sesudah slip divalidasi. Slipnya menyebut apa yang berubah dan muncul di Dashboard Payroll pada **Slip Gaji Perlu Dikoreksi**.
- **Perbarui Slip Gaji** menampilkan selisih gaji bersihnya sebelum Anda memutuskan. **Koreksi** membuat slip penggantinya; **Biarkan** meminta alasan, dan alasannya masuk Jejak Audit.
- **Menaikkan jumlah penyesuaian berulang** tidak membuka lagi bulan yang sudah lewat. Berlaku mundur? Buat penyesuaian baru dengan tanggal mulainya.
- **Mengubah gaji di data lama** berlaku mundur, jadi semua slip pada masa itu ditandai. Untuk kenaikan gaji, tambahkan tanggal berlaku baru.
- **Penyesuaian yang dihapus** ikut hilang dari slip draf. Yang sudah dipakai slip tervalidasi tidak bisa dihapus; klik **Selesai** supaya tidak dipakai lagi.

**Gaji yang dikoreksi**

- **Yang ditransfer hanya jumlah bersihnya,** satu baris untuk satu orang. Slip lama belum dibayar: sebesar slip baru, dan slip lama ikut ditandai **Dibayar**. Sudah dibayar: selisihnya saja. Berlaku di File Transfer Bank dan **Buat Batch Pembayaran Gaji**.
- **Kelebihan bayar tidak masuk file.** Nama dan jumlahnya disebutkan, dan slipnya tetap **Divalidasi**. Uangnya sudah kembali? Klik **Bayar** dengan mode **Manual**. Dipotong dari gaji berikutnya? Centang slip koreksi dan slip bulan itu di daftar **Slip Gaji**, lalu pilih **Bayar** di menu **Tindakan**.
- **Jendela Bayar menyebut jumlah bersihnya** sebelum Anda membayar.
- **Bonus dan potongan sekali jalan** ikut dihitung lagi di slip baru.
- **Setel ke Draf** bisa dipakai selama jurnalnya belum diposting Keuangan.
- **Tandai Belum Dibayar** membuka lagi semua slip dalam transfer yang sama.

**Keluar atau naik gaji di tengah bulan**

- **Karyawan yang keluar** tetap mendapat satu slip di bulan terakhirnya walau sudah diarsipkan. Gajinya dihitung sampai tanggal akhir kontrak.
- **Belum punya slip?** Namanya muncul di Dashboard Payroll pada **Karyawan Keluar Belum Punya Slip**. Yang diarsipkan tanpa tanggal keluar juga muncul di sana, tetapi tidak dibuatkan slip sampai tanggalnya diisi.
- **Gaji yang berubah** dihitung menurut hari kerjanya: gaji lama sampai sehari sebelum berlaku, lalu gaji baru. Slip mencantumkan kedua angkanya.
- Slip yang sudah divalidasi tidak dihitung ulang.

**Kemampuan**

- Aturan gaji tetap, persentase, atau rumus
- Penyesuaian sekali atau berulang
- Laporan
- **Jejak Audit** di **Payroll ▸ Laporan ▸ Log**: perubahan gaji, PTKP, penyesuaian, isi slip yang diubah manual, dan tarif, lengkap dengan nilai lama, nilai baru, dan orangnya. Cari menurut nama karyawan atau saring menurut tanggal. Penyesuaian yang dihapus tetap tercatat di riwayat karyawannya.

**Batasan saat ini**

- Satu aturan gaji terhubung ke satu struktur.
- Tunjangan tidak ikut diprorata saat gaji berubah; sesuaikan di Input Gaji bila perlu.

## Kebijakan Penggajian

`clickerp_payroll_policy` — Aturan perusahaan Anda sendiri, dan sistem yang mengikutinya.

**Letak:** Payroll ▸ Konfigurasi ▸ Kebijakan Penggajian · Payroll ▸ Kehadiran · Absensi ▸ Lembur

Tidak ada yang berubah pada slip gaji sampai Anda mengklik **Berlakukan**. Pemasangan hanya menyiapkan **Kebijakan Umum** yang belum berlaku.

**Cara memakai**

1. Buka **Kebijakan Umum**, lalu sesuaikan bagian yang perlu. Tiap bagian bisa dimatikan.
2. Klik **Coba Hitung** dan pilih karyawan serta bulannya. Slip yang sekarang dan hasil aturan baru tampil berdampingan; tidak ada yang tersimpan.
3. Klik **Berlakukan**. Slip berikutnya memakai aturan itu.

**Yang bisa diatur**

| Bagian | Pilihan |
|---|---|
| Lembur | Disetujui atasan, langsung dari absensi, atau diisi HR · tarif pemerintah, bertingkat sendiri, atau rupiah tetap · batas jam · siapa yang tidak mendapat |
| Terlambat | Jam masuk dan toleransi · per menit, jumlah tetap, berjenjang, uang harian hangus, atau hanya dilaporkan |
| Tidak hadir | Dipotong otomatis, menunggu keputusan HR, atau tidak dipotong |
| Uang harian | Beberapa jenis, misalnya makan dan transpor, dengan tarif dan syarat hadirnya |
| Periode absensi | Akhir bulan atau tanggal tutup, misalnya tanggal 25 |
| Kirim slip | Lewat email atau tidak, dan sandi PDF-nya |

**Beda aturan untuk sebagian orang?** Buat kebijakan lain dan isi **Untuk Siapa**: departemen, jabatan, atau orang. Yang paling khusus yang dipakai. Aturan berubah? Klik **Ubah Mulai Bulan Depan**; slip lama tetap memakai aturan lamanya.

**Lembur**

- Karyawan mengajukan di **Absensi ▸ Lembur**, atasannya menyetujui. Tidak ada yang bisa menyetujui lemburnya sendiri.
- Yang dibayar adalah jam yang disetujui dan benar-benar ada di absensi.
- Lembur yang melewati pukul 00.00 tetap milik hari datangnya. Jam sesudah tengah malam tidak dianggap absen masuk keesokan harinya.
- Disetujui setelah slipnya divalidasi? Dibayar di slip berikutnya, selama belum lewat 92 hari.
- Tarif di bawah ketentuan pemerintah diberi catatan, tetapi tidak dihalangi.

**Terlambat dan tidak hadir**

- HR memutuskan di **Payroll ▸ Kehadiran ▸ Terlambat dan Tidak Hadir**: **Dipotong**, **Dinas Luar**, **Lupa Absen**, atau **Tidak Dipotong**. Slip yang masih draf langsung ikut.
- Ketidakhadiran yang belum diputuskan tidak dipotong. Cuti dan hari libur tidak dihitung tidak hadir.
- Hari yang belum lewat saat slip dibuat dihitung di slip berikutnya.
- Rinciannya per hari ada di tab **Rincian Kehadiran** pada slip.

**Kirim slip lewat email**

- Klik **Kirim Slip lewat Email** di pay run. Setiap orang menerima PDF bersandi miliknya sendiri.
- Bawaannya, sandinya tanggal lahir. Yang datanya belum lengkap atau emailnya gagal disebutkan namanya.
- Perlu server email keluar yang sudah diatur.

**THR**

**Letak:** Payroll ▸ Slip Gaji ▸ Siapkan THR · Payroll ▸ Konfigurasi ▸ Aturan THR

1. Buka **Siapkan THR** dan isi tanggal hari rayanya.
2. Periksa usulannya. Tiap karyawan tampil dengan masa kerja, upah sebulan, dan THR-nya. Yang belum berhak dan yang sudah punya ditandai.
3. Ubah jumlahnya bila perlu, lalu klik **Buat THR**. THR ikut slip gaji bulan yang dipilih.

- **Bawaannya mengikuti ketentuan pemerintah:** 12 bulan atau lebih mendapat satu bulan upah, 1 sampai 11 bulan mendapat bagiannya, dan dibayar paling lambat 7 hari sebelum hari raya.
- **Semuanya bisa diatur** di **Aturan THR**: masa kerja, tunjangan yang ikut dihitung, kelipatan menurut lama bekerja, pembulatan, batas bayar, dan pengingatnya. Aturan yang lebih rendah dari ketentuan pemerintah disebutkan di sana.
- **Tidak bisa dobel.** Menjalankannya dua kali, atau THR yang sudah diketik manual, tetap terhitung satu.
- **Diingatkan tujuh hari kerja sebelum batas bayar,** selama masih ada yang belum dibuatkan. Tanggalnya diambil dari **Hari Libur Perusahaan**, atau diisi sendiri di **Aturan THR**.
- **Yang baru keluar** tampil sebagai **Perlu diperiksa** dan tidak dicentang; Anda yang memutuskan.

**Batasan saat ini**

- THR dibayar bersama slip gaji. Bila akhir bulan melewati batas bayar, jendelanya memperingatkan dan slip itu harus dibayar lebih awal.
- Pengingat THR, upah per jam, dan karyawan yang baru keluar baru diuji dengan data contoh.
- Rumus yang sangat khusus tetap dibuat di **Aturan Gaji**. Tarif BPJS dan PPh 21 tetap di **Parameter Aturan**.
- **Baru diuji dengan data contoh.** Minta konsultan memeriksa aturan lembur dan potongan sebelum dipakai menggaji sungguhan.
- Pengiriman email belum dicoba lewat server email sungguhan.

## Kendali Penggajian

`clickerp_hcm_payroll` — Gaji diperiksa sebelum dibayar, dan setiap angkanya bisa dijelaskan.

**Letak:** Payroll ▸ Slip Gaji ▸ Kejanggalan dan Kasbon · Payroll ▸ Konfigurasi ▸ Gaji ▸ Pemeriksaan Tarif · Karyawan ▸ Konfigurasi ▸ Kebijakan SDM ▸ Penggajian

Cara menggajian tidak berubah sampai **Gaji Diperiksa Orang Lain Sebelum Dikunci** dinyalakan di Kebijakan SDM.

**Setelah dinyalakan**

1. Hitung pay run seperti biasa. **Kejanggalan** menyebut apa yang ganjil, dari mana datanya, dan cara membereskannya.
2. Klik **Kirim untuk Diperiksa**. Penyetujunya mendapat kegiatan.
3. Orang lain menyetujui, lalu gajinya terkunci. Penyiapnya tidak bisa menyetujui sendiri.

**Yang diperiksa sebelum gaji dikunci**

- Slip ganda, gaji minus, dan gaji bersih yang berubah jauh dari bulan lalu
- Rekening kosong, baru diganti, atau masih menunggu persetujuan
- Gaji pokok yang masih nol
- Lembur dan cuti yang belum diputuskan, serta karyawan tanpa absensi
- Tarif pajak dan BPJS yang belum diperiksa Manajer Keuangan
- Barang kantor atau kasbon karyawan yang keluar
- Komisi yang belum dikunci

**“Kenapa angka gaji saya seperti ini?”** Di slipnya, karyawan bisa membuka asal setiap angka: dasar hitungannya, tarifnya, dan hari kerjanya.

**Kasbon.** Karyawan mengajukan dari Kepegawaian Saya. Setelah disetujui dan uangnya dibayarkan, cicilannya dipotong sendiri dari slip gaji. Batas jumlah dan lamanya diatur di Kebijakan SDM.

**Pengeluaran karyawan** tetap di Pengeluaran. Yang ditambahkan: wajib berbukti mulai jumlah tertentu, peringatan klaim ganda dan lewat batas jabatan, serta larangan menyetujui klaim sendiri.

**Batasan saat ini**

- Tarif pajak dan BPJS bawaannya hanya untuk mencoba. [Aturan hitungannya](../hcm/PAYROLL_RULES.md) menyebut apa yang harus dipastikan dulu.
- Bila gaji tidak dijurnal, piutang kasbon di pembukuan tidak berkurang sendiri.
- **Baru diuji dengan data contoh.** Bandingkan satu bulan dengan hitungan Anda sekarang sebelum dipakai.

## Rekap Setoran

`clickerp_hcm_payroll` — Jumlah BPJS Kesehatan, BPJS Ketenagakerjaan, dan PPh 21 yang harus disetor tiap bulan.

**Letak:** Payroll ▸ Slip Gaji ▸ Rekap Setoran · Penagihan ▸ Akuntansi ▸ Rekap Setoran Gaji · tombol **Setoran** di pay run

**Cara memakai**

1. Kunci atau validasi gajinya. Ketiga jumlahnya langsung tercatat, dan penerimanya mendapat satu tugas untuk tiap setoran.
2. Bayar sejumlah **Belum Disetor**, lalu bukukan ke akun utangnya. Tugasnya selesai sendiri.
3. Dibayar tanpa pembukuan di sini? Isi **Nomor Bukti**, lalu klik **Sudah Disetor**.

**Aturannya**

- Tenggat, penerima, dan selisih pembulatannya diatur di **Kebijakan SDM ▸ Penggajian**. Pastikan tanggalnya ke aturan yang berlaku.
- BPJS Kesehatan bisa jatuh tempo di bulan gajinya sendiri: nyalakan **BPJS Kesehatan Dibayar di Bulan yang Sama**.
- Pay run tambahan dan koreksi ikut dihitung. Setoran sebagian tetap terbuka dengan sisanya.
- Rincian per karyawan hanya untuk petugas gaji. Akuntan melihat jumlahnya saja.

**Batasan saat ini**

- Pembayaran hanya dikenali bila aturan gajinya punya akun utang.
- Denda, bunga, dan hari libur tidak diperhitungkan.

## Komisi Penjualan

`clickerp_hcm_commission` — Komisi dari uang yang sudah diterima, bukan dari penawaran atau piutang.

**Letak:** Payroll ▸ Komisi · Payroll ▸ Konfigurasi ▸ Gaji ▸ Skema Komisi

**Cara memakai**

1. Buat **Skema Komisi**: siapa yang memakainya, dihitung dari apa, dan berapa persen. Tarifnya bisa bertingkat.
2. Komisi bulan lalu disiapkan sendiri setiap hari. Periksa di **Komisi Bulanan**, lalu klik **Kirim untuk Diperiksa**.
3. Orang lain mengklik **Setujui dan Kunci**. Jumlahnya masuk ke slip gaji berikutnya.

**Yang bisa diatur**

| Bagian | Pilihan |
|---|---|
| Dihitung dari | Uang yang sudah diterima, atau margin dari faktur yang sudah dibayar |
| Untuk penjualan | Semua, pelanggan baru, pelanggan lama, atau dukungan teknis |
| Bertingkat | Tiap bagian memakai tarif tingkatnya, atau seluruhnya memakai tarif yang tercapai |
| Penyetuju | Peran atau orang tertentu di Kebijakan SDM |

- **Dikerjakan beberapa orang?** Pembagiannya diusulkan dari [Kontribusi Penjualan](penjualan-layanan.md#kontribusi-penjualan) dan berlaku setelah disetujui. Bisa juga diisi sendiri di **Pembagian Komisi**, oleh orang yang tidak ikut menerimanya. Tanpa pembagian, komisinya penuh untuk penjual di faktur.
- **Barang diretur setelah komisinya dibayar?** Komisinya ditarik kembali di bulan berikutnya, sebanding nilainya. Bila hasilnya minus, sisanya dibawa ke bulan depan dan tidak memotong gaji pokok.
- **Modal barang belum pasti?** Komisinya ditahan sampai Manajer Keuangan memastikannya, bukan dihitung nol.
- **Penjualnya keluar sebelum fakturnya lunas?** Penagihannya pindah ke penerus, sedangkan omzet dan komisinya tetap milik penjual asal. Ubah di Aturan SDM ▸ Komisi bila perusahaan memberikannya kepada penerus.
- **Ada faktur lunas yang belum berkomisi?** Pita di Komisi Bulanan menulis penjual dan sebabnya. **Lengkapi** membuka data yang kurang, dan **Tidak Berkomisi** menandai penjualnya untuk seterusnya.
- **Direksi hanya melihat totalnya, dan hanya bila ditunjuk** di Kebijakan SDM. Layar **Total Komisi** berisi bulan, jumlah, dan status, tanpa nama.
- **Satu faktur tidak bisa dibayar dua kali** untuk orang yang sama.
- Penerima komisi melihat rinciannya sendiri di Kepegawaian Saya setelah dikunci, dan tidak bisa menyetujuinya.

**Batasan saat ini**

- Komisi diakui saat faktur lunas penuh. Uang muka dan cicilan belum menghasilkan komisi.
- Skema yang sudah dipakai tidak bisa diubah; akhiri, lalu buat yang baru.
- Bila penerima komisi bulan itu hanya satu orang, totalnya sama dengan komisi orang tersebut.
- Baru diuji dengan data contoh.

## Payroll Indonesia

`clickerp_payroll_id` — BPJS, PPh 21, dan THR di atas Payroll.

**Letak:** Payroll ▸ Konfigurasi ▸ Gaji ▸ Parameter Aturan · Payroll ▸ Laporan ▸ Rekap Pajak Tahunan

**Cara memakai**

1. Isi status PTKP, NPWP, dan nomor BPJS karyawan.
2. Periksa tarif di Parameter Aturan.
3. Jalankan pay run seperti biasa; potongan dihitung otomatis.

**Kemampuan**

- BPJS Kesehatan, JHT, JP, JKK, dan JKM
- PPh 21 dengan TER dan penghitungan masa pajak terakhir
- Iuran BPJS dari gaji yang dibayar bulan itu, termasuk saat gaji berubah di tengah bulan
- Tarif berversi tanggal, dapat diubah tanpa mengubah kode
- Rekap pajak tahunan per karyawan, bisa diunduh ke Excel

**Rekap Pajak Tahunan**

Klik **Baru**, pilih tahunnya, lalu simpan. Penghasilan dan PPh 21 setahun tiap karyawan terisi dari slip yang sudah divalidasi, untuk disalin ke bukti potong di Coretax. Kolom **Perlu Diperiksa** menyebut yang NIK/NPWP-nya belum lengkap atau yang dipotong terlalu banyak atau kurang.

Centang **Disetahunkan** hanya untuk orang yang baru menjadi atau berhenti menjadi wajib pajak dalam negeri di tengah tahun, misalnya pekerja asing.

**Batasan saat ini**

- **Verifikasi tarif dan hasil hitungan sebelum dipakai untuk penggajian sungguhan.**
- Slip bulan terakhir karyawan yang masuk atau keluar di tengah tahun masih menyetahunkan penghasilannya. Rekap menampilkan selisihnya; mintakan pendapat konsultan pajak.
- Rekap pajak bukan formulir resmi, dan belum bisa diimpor langsung ke Coretax.
- Pesangon tidak lewat slip gaji; hitungannya ada di [Hak Akhir](#hak-akhir). Jumlah THR disiapkan di [Kebijakan Penggajian](#kebijakan-penggajian).

## Hak Akhir

Pesangon, penghargaan masa kerja, penggantian sisa cuti, dan uang kompensasi kontrak dihitung dari Keluar Kerja, disetujui orang kedua, lalu menjadi tagihan.

**Cara memakai**

1. Buka proses keluarnya di **Karyawan ▸ Masuk dan Keluar ▸ Keluar Kerja**, lalu klik **Hitung Hak Akhir**.
2. Periksa **Alasan Berhenti**. Mengundurkan diri, pensiun, dan meninggal sudah terpilih dari proses keluarnya. Masa kerja, upah, dan sisa cuti terisi sendiri, dan pasalnya tampil di samping jumlahnya.
3. Klik **Ajukan**. Atasan Anda yang memutuskan. Bila tidak ada atasan, Anda memutuskan sendiri dan hal itu dicatat.
4. Setelah disetujui, tagihannya masuk ke Keuangan. Klik **Cetak Rincian** untuk karyawannya.

**Yang perlu diatur sekali**

- **Kebijakan SDM**, bagian **Keluar Kerja**: akun beban, akun utang pajak, dan penerima tagihannya. Pilih juga jenis cuti tahunannya, supaya sisa cuti terbaca.
- **Payroll ▸ Konfigurasi ▸ Aturan Hak Akhir**: tabel masa kerja, pengali tiap alasan, dan lapisan pajak. Bila aturannya berubah, duplikat lalu isi tanggal berlakunya. Hitungan lama tetap.

**Batasan saat ini**

- **Angka bawaannya belum diperiksa konsultan.** Pengali disalin dari teks PP 35/2021. Lapisan pajaknya berasal dari PP 68/2009 dan PMK 16/PMK.03/2010, dan baru dicocokkan lewat artikel pajak.
- Pajak uang kompensasi kontrak tidak dihitung. Tanyakan perlakuannya ke konsultan pajak.
- Besar uang pisah diisi sendiri, karena mengikuti perjanjian kerja atau peraturan perusahaan.
- Cicilan yang lebih lama dari dua tahun kalender dan bukti potong Coretax belum tersedia.

## Penilaian kinerja

`clickerp_appraisals` — Siklus penilaian, sasaran, dan umpan balik 360°.

**Letak:** Appraisal ▸ Appraisal · Appraisal ▸ Sasaran · Appraisal ▸ Luncurkan Kampanye

**Cara memakai**

1. Atur templat dan jadwalnya, atau luncurkan kampanye untuk banyak karyawan. **Jadwalkan & Kabari** langsung mengabari karyawan dan memberi tugas ke penilainya.
2. Karyawan dan manajer mengisi umpan balik; isinya tersembunyi sampai dibagikan.
3. Bahas hasilnya, lalu klik **Tandai Selesai**.

**Kemampuan**

- Beberapa penilai
- Atasan yang tidak punya akun digantikan atasannya. Karyawan tanpa atasan dinilai **Penilai Pengganti** yang dipilih di jendelanya
- Keterampilan dan sasaran
- Umpan balik 360° lewat survei

**Batasan saat ini**

- Pengingat otomatis untuk umpan balik 360° belum tersedia.

## Kinerja Kerja

`clickerp_performance` — SLA, nilai kinerja, beban kerja, dan hambatan proses, dihitung dari dokumen yang sudah dikerjakan.

**Letak:** Kinerja ▸ Kinerja Saya · Kinerja ▸ Tim · Kinerja ▸ Organisasi · Kinerja ▸ Pekerjaan · Kinerja ▸ Konfigurasi

**Cara memakai**

1. Tinjau **Konfigurasi ▸ Kebijakan SLA** dan **Profil KPI**. Angka bawaannya hanya titik awal.
2. Pastikan atasan, departemen, dan jadwal kerja setiap karyawan terisi.
3. Bekerjalah seperti biasa. Inquiry, sourcing, penawaran, pembelian, tagihan, tiket, konten, cuti, aktivitas, dan persetujuan terukur sendiri.
4. Setiap orang membuka **Kinerja Saya**; atasan membuka **Anggota Tim** dan **Beban Kerja**. Klik angka untuk melihat dokumennya.
5. Angka terasa keliru? Klik **Ajukan klarifikasi** pada pekerjaannya. Pemutusnya mendapat aktivitas, Anda dikabari hasilnya, dan koreksinya tercatat.
6. Setelah semua klarifikasi selesai, kunci periodenya.

**Kemampuan**

- Jam kerja, libur, dan cuti ikut dihitung. Waktu menunggu pihak luar atau persetujuan dipisahkan dari waktu mengerjakan
- Pengalihan membagi kredit menurut waktu masing-masing; delegasi tidak mengubah penanggung jawab
- Peta hambatan membedakan beban berlebih, proses yang menunggu, dan yang perlu pendampingan
- Data yang kurang ditulis "tidak tersedia", bukan nol
- Penilaian memuat hasil kinerjanya, tanggapan karyawan, pendampingan, dan rencana perbaikan
- Tidak ada peringkat antar-orang, dan semua angka dihitung tanpa AI

**Batasan saat ini**

- Dokumen yang selesai sebelum modul dipasang tidak diukur.
- Metrik percakapan OmniCRM belum tersedia karena OmniCRM belum menyediakannya.
- Nilai ini bahan pembicaraan, **bukan dasar tunggal** untuk sanksi, gaji, atau pemutusan kerja.

Belajar langkah demi langkah: [tutorial Kinerja kerja](https://kundiharto.github.io/ClickERP/aplikasi/kinerja-kerja/). Rumus dan rincian teknis: [Kinerja Kerja](../work-performance.md).

## Pengembangan Karyawan

`clickerp_hcm_growth` — Penilaian dengan bobot dan bukti, beban kerja, keahlian, dan pelatihan, di atas data yang sudah ada.

**Letak:** Appraisal ▸ Konfigurasi ▸ Templat · Kinerja ▸ Tim ▸ Radar Beban dan Tambahan Orang · Karyawan ▸ Keahlian dan Pelatihan

**Cara memakai**

1. Isi **Indikator Berbobot** di templat penilaian. Jumlah bobotnya harus 100%.
2. Mulai penilaian seperti biasa. Angka kinerja, sasaran, penjualan, dan layanan terisi sendiri beserta buktinya; penilai mengisi perilaku dan kemampuan.
3. Bila perlu, pemegang hak **menyesuaikan nilai** dengan alasan. Nilai asalnya tetap tersimpan.
4. Selesaikan penilaiannya, lalu buat rencana pelatihan dari hal yang paling lemah.

**Sumber angka**

| Sumber | Dari |
|---|---|
| Nilai gabungan, kecepatan, produktivitas, kualitas | Kinerja Kerja. Waktu menunggu orang lain disebut terpisah |
| Sasaran | Sasaran yang jatuh tempo pada periode itu |
| Penjualan bersih terhadap target | Laporan Penjualan, hanya bulan yang utuh dan punya target |
| Tiket sesuai SLA dan kepuasan pelanggan | Layanan. Tiket yang tidak dinilai pelanggan tidak ikut dihitung |
| Perilaku dan kemampuan | Diisi karyawan dan penilainya |

- **Datanya kurang?** Tertulis **Belum Ada Data** atau **Contoh Terlalu Sedikit**, dan nilai akhirnya ditahan. Tidak pernah dianggap nol.
- **Radar Beban** menghitung indeks tiap minggu dan menyebut penyebabnya. Ini petunjuk pekerjaan, bukan penilaian kesehatan.
- **Tambahan Orang** diajukan atasan dan diputuskan orang lain. Yang disetujui hanya menambah target lowongan.
- **Peta Keahlian** menandai keahlian penting yang hanya dikuasai satu orang.
- **Pelatihan** diusulkan dari keahlian yang kurang, sertifikat yang segera habis, hasil kinerja, dan alasan penawaran kalah yang Anda hubungkan dengan sebuah keahlian. Usulan baru berjalan setelah disetujui orang.
- **Perjalanan** di data karyawan menyatukan kontrak, jabatan, penilaian, pelatihan, penghargaan, dan peringatan menurut tanggal.

**Batasan saat ini**

- Nilai ini bahan pertimbangan. Jangan dijadikan satu-satunya dasar promosi atau pemutusan hubungan kerja.
- Usulan pelatihan karena produk baru dibuat sendiri; belum muncul otomatis saat produk diluncurkan.
- Alasan kalah dan keahlian yang kurang ditampilkan berdampingan. Belum tentu yang satu menyebabkan yang lain.
- Baru diuji dengan data contoh.

## Perekrutan Terarah

`clickerp_hcm_recruit` — Cara menilai yang sama untuk semua pelamar, sampai pelamarnya menjadi karyawan.

**Letak:** Perekrutan ▸ Lamaran · Jabatan ▸ tab Wawancara

**Cara memakai**

1. Isi **Kriteria Wawancara** di jabatannya. Bila kosong, empat kriteria umum yang dipakai.
2. Tiap pewawancara mengklik **Isi Lembar Wawancara** lalu mengirimnya. Lembar orang lain tidak terlihat sebelum dikirim.
3. Pindahkan ke tahap Penawaran, lalu isi gaji, tanggal mulai, dan jawaban pelamar.
4. Klik **Terima sebagai Karyawan**. Data karyawan dan langkah masuk kerjanya langsung dibuat.

- **Diklik dua kali?** Karyawannya tetap satu, dan riwayat lamarannya tetap ada.
- **Kontraknya mulai sesuai lamaran.** Tanggal **Mulai Bekerja** menjadi tanggal mulai kontrak, dan atasannya diisi dari kepala departemen. Ingin mengisi tanggalnya sendiri? Matikan **Kontrak Mulai Sesuai Lamaran** di Kebijakan SDM.
- **Belum punya akses.** Akunnya dibuat lewat langkah masuk kerja.
- **Tidak ada yang ditolak otomatis,** berapa pun nilainya.
- **Pelamar yang mundur** dibedakan dari yang ditolak lewat pilihan di alasan penolakan.

**Bantuan AI (mati sejak awal)**

Draf ringkasan CV, uraian jabatan, dan pertanyaan wawancara. Dinyalakan di dua tempat: `ENABLE_AI_HCM_ASSIST=true` di server, dan **Kebijakan SDM ▸ Perekrutan**. Nama, kontak, nomor identitas, dan keterangan pribadi yang dikenali dibuang sebelum dikirim ke penyedia AI Anda sendiri. Hasilnya hanya draf dan baru tersimpan setelah seseorang membacanya. AI tidak memberi nilai dan tidak memutuskan.

**Batasan saat ini**

- CV hasil pindaian tidak bisa dibaca; hanya PDF berisi tulisan atau berkas teks.
- Pembuangan data pribadi mengenali pola yang umum. Baca lagi CV yang sensitif sebelum memakai AI.
- Bantuan AI baru diuji dengan penyedia tiruan, belum dengan penyedia sungguhan.

## Wawasan SDM

`clickerp_hcm_insight` — Mendengar karyawan, mencoba perubahan, dan melihat yang paling mendesak.

**Letak:** Karyawan ▸ Wawasan · Dashboard ▸ Pimpinan SDM

**Survei tanpa nama**

1. Buat survei di **Survei Karyawan**, lalu klik **Buka Survei**.
2. Karyawan mengisinya dari Kepegawaian Saya.
3. Hasil dihitung setelah surveinya ditutup.

- **Yang disimpan hanya jawabannya,** tanpa nama, akun, waktu, atau penanda yang menyatukan jawaban satu orang. Tanda sudah mengisi disimpan terpisah dan dihapus saat survei ditutup.
- **Hasil tampil bila penjawabnya sedikitnya lima orang.** Batasnya bisa dinaikkan, tidak bisa diturunkan. Departemen kecil digabung sejak survei dibuka, dan kelompok yang masih bisa ditebak dari selisih ikut disembunyikan.
- **Komentar** hanya dibaca orang yang ditunjuk di Kebijakan SDM dan dihapus setelah masa simpannya habis.

**Simulasi Tim** menghitung dampak menambah, memindahkan, atau mengganti orang, mengurangi lembur, menambah keahlian, dan menggabungkan departemen: jumlah orang, biaya sebulan, jam kerja, dan keahlian. Data asli tidak berubah, juga setelah disetujui. Salin simulasinya untuk membandingkan beberapa pilihan.

**Lima Hal Minggu Ini** menyebut apa yang terjadi, mengapa penting, buktinya, dampaknya, dan sarannya, lengkap dengan penanggung jawab dan statusnya.

**Batasan saat ini**

- Pengelola server yang memantau database terus-menerus selama survei berjalan, atau membandingkan cadangannya, tetap bisa menebak. Catatan server juga menyimpan siapa membuka halaman, walau tidak menyimpan jawabannya.
- Komentar bisa mengungkap penulisnya dari isinya. Layarnya mengingatkan itu.
- Biaya di simulasi adalah perkiraan dari gaji pokok dan rata-rata lembur, belum termasuk iuran, pajak, dan tunjangan.
- Baru diuji dengan data contoh.
