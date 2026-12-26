# Arsitektur SDM Terpadu

Modul SDM menambah pada data karyawan, absensi, cuti, dan penggajian yang sudah ada. Tidak ada master karyawan, departemen, jabatan, atau aset kedua.

[← Kembali ke dokumen](../README.md) · [Pemilik data](DATA_OWNERSHIP.md) · [Titik sambung](INTEGRATION_MAP.md) · [Keamanan](SECURITY_MODEL.md) · [Pengujian](TEST_STRATEGY.md)

## Susunan modul

| Modul | Isinya | Bergantung pada |
|---|---|---|
| `clickerp_hcm` | Kebijakan SDM, data pribadi, rekening, dokumen, barang kantor, masuk dan keluar kerja, Kepegawaian Saya | Payroll Indonesia, Panduan, Pemeliharaan |
| `clickerp_hcm_time` | Mesin absen, koreksi, masalah absensi, libur, hak cuti, pengganti | `clickerp_hcm`, Persetujuan, Absensi, Cuti, Planning, Kebijakan Penggajian |
| `clickerp_hcm_payroll` | Pemeriksaan pay run, kejanggalan, tarif, asal angka, kasbon | `clickerp_hcm_time`, Payroll |
| `clickerp_hcm_commission` | Skema, komisi bulanan, pembagian | `clickerp_hcm_payroll`, faktur |
| `clickerp_hcm_growth` | Penilaian berbobot, beban, keahlian, pelatihan, tambahan orang, perjalanan karyawan | `clickerp_hcm_time`, Penilaian, Kinerja Kerja, keahlian bawaan |
| `clickerp_hcm_recruit` | Arti tahap, lembar wawancara, penawaran, penerimaan, bantuan AI | `clickerp_hcm_growth`, Perekrutan, Asisten AI |
| `clickerp_hcm_insight` | Survei tanpa nama, simulasi, lima hal mingguan | `clickerp_hcm_recruit` |
| `clickerp_roles` | Penghubung ke penjualan, pembelian, proyek, layanan, Insights, dan WhatsApp | semuanya |

Modul SDM tidak mengenal modul penjualan. Modul lain mendaftar lewat `clickerp_roles`, sehingga SDM tetap bisa dipasang tanpa penjualan.

## Keputusan rancangan

- **Satu kebijakan per perusahaan.** `hcm.policy._for(company)` adalah satu-satunya sumber aturan, dan `_can(kemampuan)` satu-satunya pemeriksa hak yang bisa diatur. Panduan Pengaturan adalah tampilan lain dari baris yang sama.
- **Data pribadi tetap di kolomnya.** Jenis field `SecretChar` menyamarkan nilai untuk pengguna dan menyandikannya di database. Kode server yang berjalan sebagai sistem, misalnya penggajian, tetap mendapat nilai aslinya.
- **Status siklus hidup dihitung,** tidak diketik: dari kontrak, masa percobaan, dan proses keluar.
- **Pengganti tinggal di mesin Persetujuan** (`clickerp.approval.delegation`). Cuti, lembur, dan koreksi absen membacanya; tidak ada mesin kedua.
- **Kepegawaian Saya tidak menerima id karyawan.** Server selalu memakai karyawan milik akun yang masuk, jadi tidak ada id yang bisa diganti.
- **Berkas dokumen karyawan disimpan bersama masa berlakunya,** bukan di aplikasi Dokumen, supaya dokumen medis dan identitas tidak ikut hak folder yang lebih longgar.
- **Nilai kinerja tidak dihitung dua kali.** Penilaian membaca potret Kinerja Kerja, Laporan Penjualan, dan tiket. Sumber yang kosong berstatus belum ada data dan menahan nilai akhirnya.
- **Tahap lamaran memakai tahap bawaan** yang diberi arti. Pelamar menjadi karyawan hanya lewat satu tombol, yang mengunci barisnya lebih dulu.
- **Jawaban survei tidak punya kolom untuk orang atau waktu.** Setiap kiriman menulis ulang semua jawaban dalam urutan acak, sehingga urutan dan nomor transaksinya tidak bisa dicocokkan dengan tanda pengisian.
- **Simulasi hanya membaca.** Hasil yang diajukan dibekukan. Setelah disetujui, tambahan orang tetap lewat permintaannya sendiri.
- **Semua inti berjalan tanpa AI.** Bantuan AI perlu dinyalakan di server dan di Kebijakan SDM.

## Pekerjaan terjadwal

| Pekerjaan | Aman diulang karena |
|---|---|
| Pengingat dokumen, kontrak, masa percobaan, aset | Satu pengingat per ambang, dicatat di `hcm.reminder` |
| Penemuan masalah absensi | Kunci unik per kejadian; yang sudah beres ditutup sendiri |
| Hak cuti tahunan | Unik per karyawan, jenis cuti, dan tahun |
| Mulai dan akhir pengganti | Status disamakan ulang dari tanggalnya |
| Akhir akses karyawan keluar | Hanya yang dijadwalkan dan sudah lewat harinya |
| Beban kerja mingguan | Satu baris per karyawan per minggu |
| Usulan pelatihan | Kunci unik per alasan; yang dibatalkan orang tidak diusulkan lagi |
| Penutupan survei dan penghapusan komentar | Hanya yang lewat tanggalnya |
| Lima hal mingguan | Unik per hal per minggu; yang sudah diambil orang tidak ditimpa |

## Menambah sesuatu

| Kebutuhan | Yang diperluas |
|---|---|
| Aturan perusahaan baru | Field di `hcm.policy`, `_step_keys`, dan `_summary_lines` |
| Pekerjaan lain yang ditinggalkan karyawan keluar | `hcm.offboarding._impact_sources()` |
| Bagian baru di Kepegawaian Saya | `hcm.my.space._section_names()` dan `_section_<nama>()` |
| Sumber nilai baru | `hcm.review.line._read_source()` dan pilihan `source` |
| Hal baru di ringkasan mingguan | `hcm.brief.item._sources()` dan `_find_<nama>()` |
| Data pribadi baru | `SecretChar` pada fieldnya; tombol Lihat dan pencatatan ikut sendiri |
