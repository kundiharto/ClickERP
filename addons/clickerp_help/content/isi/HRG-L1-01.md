## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf HR |
| **Dibantu oleh** | Direksi yang menyetujui, dan Manajer SDM |
| **Dipakai saat** | Setiap akhir bulan |
| **Yang harus sudah ada** | Kontrak dan gaji setiap karyawan sudah berlaku |
| **Hasil akhir** | Semua slip berstatus **Divalidasi** dan siap ditransfer |

## 2. Skenario Lapangan

Tanggal 28. Gaji 24 orang harus siap dalam dua hari. Bulan lalu satu orang tidak menerima transfer karena rekeningnya kosong, dan baru diketahui saat ia bertanya.

Kekurangan seperti itu sudah tertulis di pay run sejak pertama dibuat, di kolom **Peringatan**.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Payroll ▸ Slip Gaji ▸ Pay Run**, lalu pilih **Gaji Desember 2026**.
2. Baca kolom **Peringatan** dan **Dasar Hitungan** di setiap baris.
3. Buka satu slip dan cocokkan gaji pokok, BPJS, PPh, dan gaji bersihnya.

Cukup dibaca. Jangan membuat pay run baru untuk bulan yang sudah ada.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf HR**

1. Buka **Payroll ▸ Slip Gaji ▸ Pay Run**. Pastikan bulan ini belum punya pay run.
2. Buka **Payroll ▸ Slip Gaji ▸ Mulai Pay Run**. Periksa **Struktur Gaji** dan **Periode**, lalu klik **Lanjutkan**. Slip semua karyawan langsung terhitung.
3. Baca kolom **Peringatan** dan **Dasar Hitungan**. Betulkan datanya di sumbernya, lalu klik **Hitung Ulang Slip**.
4. Klik **Minta Persetujuan**.

> **Estafet ke Direksi:** sebutkan total **Neto**, bedanya dengan bulan lalu, dan sebabnya.

**Direksi**

5. Periksa totalnya, lalu klik **Setujui**.

**Manajer SDM**

6. Klik **Validasi**. Staf HR juga bisa melakukannya bila tidak ada peringatan yang tersisa.

> **Estafet ke Keuangan:** slipnya sudah sah. Lanjutkan ke pembayaran lewat tombol **Bayar** di pay run yang sama.

## 5. Aturan & Guardrail di Balik Layar

- **Pay run yang masih memuat peringatan hanya bisa divalidasi Manajer SDM.** Staf HR ditolak dengan sebabnya.
- **Persetujuan diminta bila aturannya menyala.** Validasi ditolak sampai penyetuju memutuskan.
- **Karyawan yang keluar bulan ini tetap ikut**, walau datanya sudah diarsipkan.
- **Kolom Dasar Hitungan** menjelaskan slip yang tidak penuh sebulan, misalnya karena baru masuk atau gajinya berubah.
- **Pay run yang sudah divalidasi tidak bisa dihapus.** Setelah sah, karyawan bisa membuka slipnya sendiri.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| “Hanya Administrator Payroll yang bisa memvalidasi…” | Masih ada peringatan di salah satu slip | Selesaikan peringatannya, atau minta Manajer SDM memeriksa lalu memvalidasi |
| “…memerlukan persetujuan…” | Penyetuju belum memutuskan | Klik **Minta Persetujuan**, lalu tunggu keputusannya |
| “Rekening bank karyawan belum diisi” | Rekening gajinya kosong | Karyawan mengajukan lewat **Ganti Rekening Gaji** di Kepegawaian Saya. Slipnya tetap bisa disahkan, tetapi belum bisa ditransfer |
| Peringatan slip lain pada periode yang sama | Pay run bulan itu sudah pernah dibuat | Hapus pay run draf yang tidak dipakai sebelum memvalidasi |

## 7. Checklist Selesai dengan Benar

- [ ] Hanya ada satu pay run bulanan untuk periode itu.
- [ ] Jumlah slip sama dengan jumlah karyawan yang seharusnya digaji.
- [ ] Setiap peringatan sudah selesai atau diketahui Manajer SDM.
- [ ] Semua slip berstatus **Divalidasi**.
