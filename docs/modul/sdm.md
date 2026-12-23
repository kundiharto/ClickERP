# Sumber Daya Manusia

Penggajian dan penilaian kinerja, dengan data gaji yang hanya terlihat oleh peran SDM yang berhak.

[← Kembali ke README](../../README.md) · [Semua dokumen](../README.md) · [Tutorial langkah demi langkah](../../tutorial/README.md)

| Modul | Kegunaan |
|---|---|
| [Payroll](#payroll) | Struktur gaji, slip gaji, pay run, dan jurnal. |
| [Payroll Indonesia](#payroll-indonesia) | BPJS, PPh 21, dan THR di atas Payroll. |
| [Penilaian kinerja](#penilaian-kinerja) | Siklus penilaian, sasaran, dan umpan balik 360°. |

## Payroll

`clickerp_payroll` — Struktur gaji, slip gaji, pay run, dan jurnal.

**Letak:** Payroll ▸ Slip Gaji ▸ Pay Run · Payroll ▸ Konfigurasi ▸ Gaji

**Cara memakai**

1. Lengkapi kontrak dan struktur gaji karyawan.
2. Mulai pay run untuk satu periode; slip dihitung dari jadwal kerja, libur, dan cuti.
3. Tinjau, validasi, lalu catat pembayarannya.

**Kemampuan**

- Aturan gaji tetap, persentase, atau rumus
- Penyesuaian sekali atau berulang
- Laporan dan jejak audit

**Batasan saat ini**

- Satu aturan gaji terhubung ke satu struktur.
- Integrasi absensi dan pengiriman slip otomatis belum tersedia.

## Payroll Indonesia

`clickerp_payroll_id` — BPJS, PPh 21, dan THR di atas Payroll.

**Letak:** Payroll ▸ Konfigurasi ▸ Gaji ▸ Parameter Aturan

**Cara memakai**

1. Isi status PTKP, NPWP, dan nomor BPJS karyawan.
2. Periksa tarif di Parameter Aturan.
3. Jalankan pay run seperti biasa; potongan dihitung otomatis.

**Kemampuan**

- BPJS Kesehatan, JHT, JP, JKK, dan JKM
- PPh 21 dengan TER dan penghitungan masa pajak terakhir
- Tarif berversi tanggal, dapat diubah tanpa mengubah kode

**Batasan saat ini**

- **Verifikasi tarif dan hasil hitungan sebelum dipakai untuk penggajian sungguhan.**
- THR diisi manual; bukti potong 1721-A1, pesangon, dan lembur otomatis belum tersedia.

## Penilaian kinerja

`clickerp_appraisals` — Siklus penilaian, sasaran, dan umpan balik 360°.

**Letak:** Appraisal ▸ Appraisal · Appraisal ▸ Sasaran · Appraisal ▸ Luncurkan Kampanye

**Cara memakai**

1. Atur templat dan jadwalnya, atau luncurkan kampanye untuk banyak karyawan.
2. Karyawan dan manajer mengisi umpan balik; isinya tersembunyi sampai dibagikan.
3. Bahas hasilnya, lalu klik **Tandai Selesai**.

**Kemampuan**

- Beberapa penilai
- Keterampilan dan sasaran
- Umpan balik 360° lewat survei

**Batasan saat ini**

- Pengingat otomatis untuk umpan balik 360° belum tersedia.
