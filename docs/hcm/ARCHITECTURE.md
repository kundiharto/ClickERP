# Arsitektur SDM Terpadu

Modul SDM menambah pada data karyawan, absensi, cuti, dan penggajian yang sudah ada. Tidak ada master karyawan, departemen, jabatan, atau aset kedua.

[← Kembali ke dokumen](../README.md) · [Pemilik data](DATA_OWNERSHIP.md) · [Titik sambung](INTEGRATION_MAP.md) · [Keamanan](SECURITY_MODEL.md) · [Pengujian](TEST_STRATEGY.md)

## Susunan modul

| Modul | Isinya | Bergantung pada |
|---|---|---|
| `clickerp_hcm` | Kebijakan SDM, data pribadi, rekening, dokumen, barang kantor, masuk dan keluar kerja, Kepegawaian Saya | Payroll Indonesia, Panduan, Pemeliharaan |
| `clickerp_hcm_time` | Mesin absen, koreksi, masalah absensi, libur, hak cuti, pengganti | `clickerp_hcm`, Persetujuan, Absensi, Cuti, Planning, Kebijakan Penggajian |
| `clickerp_roles` | Penghubung ke penjualan, pembelian, proyek, layanan, Insights, dan WhatsApp | semuanya |

Modul SDM tidak mengenal modul penjualan. Modul lain mendaftar lewat `clickerp_roles`, sehingga SDM tetap bisa dipasang tanpa penjualan.

## Keputusan rancangan

- **Satu kebijakan per perusahaan.** `hcm.policy._for(company)` adalah satu-satunya sumber aturan, dan `_can(kemampuan)` satu-satunya pemeriksa hak yang bisa diatur. Panduan Pengaturan adalah tampilan lain dari baris yang sama.
- **Data pribadi tetap di kolomnya.** Jenis field `SecretChar` menyamarkan nilai untuk pengguna dan menyandikannya di database. Kode server yang berjalan sebagai sistem, misalnya penggajian, tetap mendapat nilai aslinya.
- **Status siklus hidup dihitung,** tidak diketik: dari kontrak, masa percobaan, dan proses keluar.
- **Pengganti tinggal di mesin Persetujuan** (`clickerp.approval.delegation`). Cuti, lembur, dan koreksi absen membacanya; tidak ada mesin kedua.
- **Kepegawaian Saya tidak menerima id karyawan.** Server selalu memakai karyawan milik akun yang masuk, jadi tidak ada id yang bisa diganti.
- **Berkas dokumen karyawan disimpan bersama masa berlakunya,** bukan di aplikasi Dokumen, supaya dokumen medis dan identitas tidak ikut hak folder yang lebih longgar.
- **Semua inti berjalan tanpa AI.**

## Pekerjaan terjadwal

| Pekerjaan | Aman diulang karena |
|---|---|
| Pengingat dokumen, kontrak, masa percobaan, aset | Satu pengingat per ambang, dicatat di `hcm.reminder` |
| Penemuan masalah absensi | Kunci unik per kejadian; yang sudah beres ditutup sendiri |
| Hak cuti tahunan | Unik per karyawan, jenis cuti, dan tahun |
| Mulai dan akhir pengganti | Status disamakan ulang dari tanggalnya |
| Akhir akses karyawan keluar | Hanya yang dijadwalkan dan sudah lewat harinya |

## Menambah sesuatu

| Kebutuhan | Yang diperluas |
|---|---|
| Aturan perusahaan baru | Field di `hcm.policy`, `_step_keys`, dan `_summary_lines` |
| Pekerjaan lain yang ditinggalkan karyawan keluar | `hcm.offboarding._impact_sources()` |
| Bagian baru di Kepegawaian Saya | `hcm.my.space._section_names()` dan `_section_<nama>()` |
| Data pribadi baru | `SecretChar` pada fieldnya; tombol Lihat dan pencatatan ikut sendiri |
