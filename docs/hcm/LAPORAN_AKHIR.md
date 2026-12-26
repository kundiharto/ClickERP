# Laporan SDM Terpadu

Keadaan pada 27 Desember 2026, di cabang `feat/smart-hcm-integrated`. Belum dipasang di server mana pun.

[← Kembali ke dokumen](../README.md) · [Panduan pemakaian](../modul/sdm.md) · [Arsitektur](ARCHITECTURE.md)

## Ringkasnya

- Ketiga gelombang selesai ditulis, diuji otomatis, dan dicoba di layar dengan data contoh.
- Semua inti berjalan tanpa AI. Bantuan AI mati sejak awal.
- **Gaji sungguhan belum boleh dijalankan** sebelum tarif pajak dan BPJS diperiksa Keuangan.

## Yang dipakai ulang dan yang baru

Dari 54 kebutuhan: 16 dipakai apa adanya, 29 dikembangkan, dan 9 baru. Buktinya per kebutuhan ada di [peta pakai ulang](HCM_REUSE_VS_GAP_MAP.md).

| | Isi |
|---|---|
| Dipakai apa adanya | Karyawan, departemen, jabatan, kontrak, absensi, jadwal, cuti, slip, pay run, jurnal, PPh 21, BPJS, penilaian, dan perekrutan |
| Baru | Perubahan rekening dua orang, jejak akses, masa berlaku dokumen, serah terima aset, impor mesin absen, koreksi absen, komisi, permintaan tambahan orang, dan survei tanpa nama |

Tidak ada daftar karyawan, departemen, jabatan, atau menu kedua. Tujuh modul baru menempel ke data yang sudah ada.

## Keadaan fitur

| Gelombang | Selesai | Sebagian |
|---|---|---|
| 1 | Data tersamar, dokumen, aset, rekening, masuk dan keluar kerja, koreksi, hak cuti, hari libur, pengganti penyetuju, Kepegawaian Saya, dasbor | Impor mesin absen: berkas CSV saja. Lokasi absen hanya petunjuk |
| 2 | Pemeriksaan dan penguncian gaji, kejanggalan, asal angka, kasbon, klaim biaya, komisi | Tarif: alat pemeriksanya ada, angkanya belum dicocokkan dengan peraturan |
| 3 | Penilaian berbobot, radar beban, tambahan orang, keahlian, pelatihan, perekrutan, survei, simulasi, Lima Hal, Pimpinan SDM | Bantuan AI: baru diuji dengan penyedia tiruan |

**Belum tersedia dari luar:** jumlah percakapan OmniCRM milik karyawan yang keluar. Layarnya meminta diperiksa di OmniCRM, dan tidak menulis nol.

**Ditunda:** usulan pelatihan otomatis saat produk baru diluncurkan, penghitungan komisi untuk faktur yang baru dibayar sebagian, bukti potong resmi, dan bab tutorial bergambar.

**Menunggu keputusan:** rumus PPh 21 untuk karyawan yang masuk di tengah tahun dan pajak yang ditanggung perusahaan. Keduanya menunggu konsultan pajak.

## Letak menunya

| Tempat | Menu |
|---|---|
| Kepegawaian Saya | Satu layar untuk setiap karyawan |
| Karyawan | Masuk dan Keluar · Berkas dan Aset · Keahlian dan Pelatihan · Wawasan · Konfigurasi ▸ Kebijakan SDM dan Panduan Pengaturan |
| Absensi | Koreksi Absensi, Masalah Absensi, dan Impor Mesin Absen |
| Cuti ▸ Konfigurasi | Isi Hari Libur |
| Payroll | Kejanggalan, Kasbon, Potret Gaji, Komisi, Pemeriksaan Tarif, dan Skema Komisi |
| Kinerja ▸ Tim | Radar Beban dan Tambahan Orang |
| Perekrutan ▸ Lamaran | Lembar Wawancara |
| Dashboard | SDM dan Pimpinan SDM |

Alamat dan hak tiap menu ada di [peta menu](../tutorials/_audit/ACTUAL_MENU_MAP.md).

## Sambungan ke modul lain

| Tersambung | Untuk |
|---|---|
| Persetujuan dan Aktivitas | Pengganti penyetuju, pengalihan pekerjaan, dan pengingat |
| Kendali Penjualan dan Laporan Penjualan | Pengalihan penawaran, target, dan komisi |
| Kinerja Kerja | Penilaian dan radar beban |
| Insights | Sembilan aturan SDM; [daftarnya](INTEGRATION_MAP.md#aturan-insights) |
| Akuntansi | Jurnal gaji, kasbon, klaim biaya, dan faktur untuk komisi |
| Aset dan peralatan | Serah terima dan pengembalian |
| Gudang | Tidak menyentuh stok; hanya pekerjaan terbuka milik karyawan yang keluar |
| WhatsApp | Hanya hubungan akun karyawan yang keluar. Tidak ada pesan yang dikirim |
| Pusat Panduan | Artikel SDM per proses, dari masuk kerja sampai keluar kerja |

## Aturan otomatis

Kesembilan aturan Insights bekerja dengan cara yang sama:

- **Pemicu:** diperiksa sekali sehari. Satu kejadian menghasilkan satu kartu.
- **Hak:** kartunya hanya sampai ke orang yang memang boleh membuka datanya.
- **Tingkat otomasi:** satu klik oleh orang. Tombolnya membuka layar atau membuat aktivitas.
- **Percobaan:** tiap aturan diuji dengan contoh yang cocok dan yang tidak cocok sebelum dinyalakan.
- **Yang berjalan tanpa orang:** tidak ada aturan yang mengubah data, mengirim pesan, atau membayar.

Pekerjaan terjadwal menyiapkan bahan, misalnya komisi bulan lalu, usulan pelatihan, dan indeks beban. Yang menulis langsung hanya hak cuti tahunan (bila dinyalakan), status kerja, penyelesaian keluar kerja yang sudah dijadwalkan orang, dan penutupan survei yang lewat tanggalnya.

## Setelan server

| Nama | Bawaan | Untuk |
|---|---|---|
| `HCM_ENCRYPTION_KEY` | Kosong | Menyandikan data pribadi di database. Tanpa kunci, datanya tetap tersamar di layar |
| `ENABLE_AI_HCM_ASSIST` | `false` | Bantuan AI perekrutan dan ringkasan komentar |

Simpan salinan kuncinya di tempat terpisah. Data yang sudah bersandi tidak bisa dibuka tanpa kunci itu.

## Sebelum dipakai menggaji

Kesebelas nilai di [Aturan Hitungan Penggajian](PAYROLL_RULES.md) belum dicocokkan dengan peraturan resminya: TER dan kategorinya, tarif Pasal 17, PTKP, biaya jabatan, tambahan tanpa NPWP, serta BPJS Kesehatan, JHT, JP, JKK, dan JKM. Keuangan yang memeriksanya di **Pemeriksaan Tarif**.

**Lembur yang melewati pukul 00.00** saat ini terhitung kurang: 22.00–01.00 menjadi 2 jam, bukan 3. Ini berasal dari Kebijakan Penggajian yang sudah ada, bukan dari modul baru, dan belum diperbaiki di cabang ini.

## Hasil pengujian

Dijalankan di database uji yang memuat hampir semua modul, sesudah digabung dengan `master` 27 Desember 2026.

- **404 tes** data karyawan, waktu kerja, pengembangan, perekrutan, wawasan, dan Konfirmasi Order: 403 lulus. Yang gagal adalah tes pengingat Konfirmasi Order, yang hanya gagal bila dijalankan antara pukul 00.00 dan 07.00 WIB.
- **646 tes** lintas modul, penggajian, komisi, dan persetujuan: 639 lulus.
  - Tiga kegagalan nyata milik SDM Terpadu sudah dibetulkan: judul panduan berupa perintah, tiga layar tanpa panduan, dan izin pay run yang terlalu lebar. Diuji ulang: **222 dari 222 lulus**.
  - Satu gagal karena modul penjaga pesanan ganda tidak terpasang di database uji. Lulus setelah dipasang.
  - Dua tes tampilan setelan masih gagal karena modul Website dan Alamat tidak terpasang di database uji.
  - Satu tes lembur lewat tengah malam gagal, juga tanpa perubahan ini. Lihat bagian penggajian di atas.

- **Dicoba di layar** dengan akun Manajer SDM, Keuangan, atasan, dan karyawan untuk setiap alur utama.
- **Dipasang di salinan data simulasi setahun**, tanpa galat, dalam satu setengah menit:
  - Data karyawan, absensi, cuti, slip, jurnal, dan pesanan sama persis sebelum dan sesudahnya.
  - Slip tiga bulan terakhir dihitung ulang: tidak ada angka yang berubah.
  - Dasar komisi sebulan cocok dengan hitungan terpisah langsung dari pembayarannya.
  - Semua layar SDM dibuka oleh setiap akun yang berhak tanpa galat. Pengajuan cuti dan Isi Hari Libur dicoba di layar.
- **Belum dilakukan:** uji beban dengan ratusan karyawan, berkas mesin absen sungguhan, sandi database dengan kunci sungguhan, dan penyedia AI sungguhan.

## Perubahan data

- Semua kolom dan tabel baru bersifat menambah. Data karyawan, absensi, cuti, dan slip lama tidak diubah.
- Tahap perekrutan bawaan berganti nama menjadi **Penawaran** dan **Diterima**, kecuali yang sudah diubah pengguna.
- Menu **Learning** bawaan menjadi **Keahlian dan Pelatihan**.

## Yang perlu disiapkan

1. Cadangkan database sebelum memasang.
2. Tinjau **Kebijakan SDM** lewat **Panduan Pengaturan** untuk tiap perusahaan.
3. Periksa tarif pajak dan BPJS, lalu nyalakan pemeriksaan gaji.
4. Bandingkan satu bulan gaji dan komisi dengan hitungan yang dipakai sekarang.
