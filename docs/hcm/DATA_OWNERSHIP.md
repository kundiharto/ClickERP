# Pemilik data SDM

Setiap data punya satu pemilik. Modul lain membaca dari pemiliknya dan tidak menyimpan salinan.

[← Kembali ke dokumen](../README.md) · [Arsitektur](ARCHITECTURE.md)

| Data | Pemilik | Ditulis oleh |
|---|---|---|
| Karyawan | `hr.employee` | Petugas SDM |
| Departemen, jabatan, kontrak, upah, atasan per tanggal | `hr.version` | Petugas SDM |
| Rekening gaji | `res.partner.bank` | Pengajuan `hcm.bank.change` yang disetujui |
| Berkas dan masa berlaku dokumen | `hcm.document` | Petugas SDM |
| Barang kantor | `maintenance.equipment` | Pemegangnya ditulis dari `hcm.asset.handover` |
| Jam absen | `hr.attendance` | Tombol absen, impor mesin, koreksi yang disetujui |
| Terlambat dan tidak hadir | `hr.attendance.exception` | Kebijakan Penggajian |
| Lupa absen, ganda, bentrok | `hcm.attendance.issue` | Pekerjaan terjadwal |
| Lembur | `hr.overtime.request` | Karyawan dan atasannya |
| Cuti dan hak cuti | `hr.leave`, `hr.leave.allocation` | Karyawan, atasan, petugas SDM |
| Hari libur | `resource.calendar.leaves` | Manajer SDM |
| Pengganti penyetuju | `clickerp.approval.delegation` | Penyetuju, atau cutinya |
| Slip dan komponen gaji | `clickerp_payroll` | Petugas penggajian |
| Pesanan, faktur, tiket, proyek | Modul masing-masing | SDM hanya menghitung dan meminta pengalihan |
| Percakapan WhatsApp | OmniCRM | Tidak disalin ke sini |

## Klasifikasi

| Tingkat | Contoh | Perlakuan |
|---|---|---|
| Terbuka di dalam perusahaan | Nama, jabatan, telepon kerja | Terlihat semua karyawan |
| Terbatas | Kontrak, dokumen kerja, absensi | SDM, atasan bila perlu, dan pemiliknya |
| Pribadi | NIK, NPWP, BPJS, alamat, HP dan email pribadi, kontak darurat | Tersamar, dicatat saat dibuka, bersandi setelah kunci dipasang |
| Sangat pribadi | Dokumen medis, gaji | Hanya pemegang hak di Kebijakan SDM atau peran penggajian |

## Masa simpan

Data tidak dihapus sendiri. Karyawan yang keluar diarsipkan supaya slip, pajak, dan transaksinya tetap bisa ditelusuri. Permintaan penghapusan data pribadi diputuskan perusahaan: periksa dulu kewajiban simpan pajak dan ketenagakerjaan, lalu kosongkan kolom pribadinya di data karyawan. Penghapusan otomatis menurut umur data belum tersedia.
