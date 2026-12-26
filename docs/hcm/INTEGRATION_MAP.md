# Titik sambung SDM

Hubungan modul SDM dengan bagian lain ClickERP, dan apa yang terjadi bila bagian itu tidak ada.

[← Kembali ke dokumen](../README.md) · [Arsitektur](ARCHITECTURE.md)

| Bagian | Yang disambungkan | Bila tidak tersedia |
|---|---|---|
| Payroll Indonesia | NPWP, BPJS, dan slip sendiri di Kepegawaian Saya | Wajib ada |
| Pemeliharaan | Daftar barang kantor dan pemegangnya | Wajib ada |
| Persetujuan | Pengganti penyetuju di semua gerbang, termasuk Kendali Penjualan | Wajib untuk Waktu Kerja |
| Kebijakan Penggajian | Lembur, terlambat, dan tidak hadir dibaca; hari yang sudah masuk slip dikunci | Wajib untuk Waktu Kerja |
| Planning | Jadwal dibaca untuk menemukan bentrok | Wajib untuk Waktu Kerja |
| Penjualan, faktur, pembelian, tiket, proyek | Pekerjaan karyawan yang keluar dihitung dan dialihkan | Barisnya tertulis "Tidak Tersedia" |
| OmniCRM | Hanya pemetaan akun WhatsApp | Percakapan selalu tertulis "Tidak Tersedia" dan diperiksa di OmniCRM |
| Insights | Lima aturan SDM, tingkat 2: disiapkan sistem, dijalankan orang | Pengingat biasa tetap berjalan |
| Kinerja Kerja | Nilai, beban, dan kapasitas dibaca dari potretnya | Wajib untuk Pengembangan Karyawan |
| Laporan Penjualan | Penjualan bersih terhadap target sebagai sumber penilaian | Tertulis "Belum Ada Data" |
| Layanan | SLA dan kepuasan pelanggan sebagai sumber penilaian | Tertulis "Belum Ada Data" atau "Contoh Terlalu Sedikit" |
| Prospek | Alasan kalah yang dihubungkan dengan keahlian menjadi usulan pelatihan | Tidak ada usulan dari sana |
| Perekrutan | Tahap, pelamar, dan pembuatan karyawan bawaan | Wajib untuk Perekrutan Terarah |
| Asisten AI | Draf ringkasan CV, uraian jabatan, pertanyaan, dan ringkasan komentar | Tombolnya menjelaskan bahwa bantuan belum dinyalakan |
| Dashboard | Pandangan SDM dan Pimpinan SDM | Kartunya tidak tampil atau tertulis "Belum ada data" |

## Aturan Insights

| Kode | Muncul saat | Penerima |
|---|---|---|
| `hcm_contract_expiring` | Kontrak habis dalam 14 hari dan belum diputuskan | SDM |
| `hcm_probation_review_due` | Masa percobaan habis dalam 7 hari | SDM |
| `hcm_attendance_anomaly_nudge` | Absensi sendiri perlu dibetulkan | Karyawannya |
| `hcm_leave_pending_approval` | Cuti menunggu keputusan dua hari atau lebih | Penyetuju, atau penggantinya |
| `hcm_asset_return_overdue` | Barang lewat tanggal kembali | Pemegangnya |
| `hcm_payroll_anomaly_blocker` | Pay run tertahan kejanggalan yang harus dibetulkan | Petugas penggajian |
| `hcm_commission_ready_review` | Komisi sebulan menunggu persetujuan | Penyetujunya |
| `hcm_reimbursement_pending` | Klaim biaya menunggu tiga hari atau lebih | Penyetujunya |
| `hcm_payslip_published` | Slip gaji baru tersedia; jumlahnya tidak disebut | Karyawannya |

Semuanya diperiksa sekali sehari, dan satu kejadian menghasilkan satu kartu. Tombolnya hanya membuka layar atau membuat aktivitas setelah diklik. Tidak ada yang berjalan sendiri sampai mengubah data.

Pesan ke luar tidak pernah terkirim sendiri dari aturan ini.
