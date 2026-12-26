## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf HR | Menemukan slip yang terdampak dan mengoreksinya |
| Direksi | Menyetujui pay run koreksi |
| Akuntan | Membayar atau menagih selisihnya |

**Dipakai saat** cuti disetujui setelah slip bulan itu disahkan. **Hasil akhirnya** slip yang benar tersimpan bersama slip lamanya, dan uang yang diterima karyawan cocok.

## 2. Skenario Lapangan

Karyawan mengambil satu hari tanpa gaji. Atasannya baru menyetujui setelah tanggal gajian.

Slipnya terlanjur dihitung penuh. HR mencatat "potong bulan depan" di buku, lalu lupa. Enam bulan kemudian tidak ada yang tahu selisihnya sudah dipotong atau belum.

## 3. Latihan Langsung di Data Sandbox 2026

1. Pilih karyawan yang slip bulan ini sudah divalidasi.
2. Buat cuti tanpa gaji satu hari di bulan yang sama, lalu setujui.
3. Buka **Payroll ▸ Dashboard**. Slipnya muncul di **Slip Gaji Perlu Dikoreksi**.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf HR**

1. Buka **Payroll ▸ Dashboard**, lalu klik **Slip Gaji Perlu Dikoreksi**.
2. Buka slipnya. Riwayatnya menyebut cuti siapa yang disetujui terlambat.
3. Klik **Perbarui Slip Gaji**. Pilih koreksi untuk slip ini saja, atau untuk semua slipnya yang terdampak.
4. Klik **Koreksi**. Sistem membuat pay run bernama **Koreksi** berisi dua slip: pembalikan slip lama dan slip baru yang benar.
5. Buka pay run koreksi itu di **Payroll ▸ Slip Gaji ▸ Pay Run**. Bandingkan slip baru dengan yang lama, lalu klik **Minta Persetujuan**.

> **Estafet ke Direksi:** sebutkan nama, tanggal cutinya, dan selisihnya.

**Direksi**

6. Periksa selisihnya, lalu klik **Setujui**.

**Staf HR**

7. Kembali ke pay run koreksi, lalu klik **Validasi**.

> **Estafet ke Keuangan:** sebutkan apakah slip lamanya sudah dibayar, dan berapa yang masih harus dibayar atau dikembalikan.

**Akuntan**

8. **Bila slip lama belum dibayar:** transfer sebesar slip baru saja. **Bila sudah dibayar:** hanya selisihnya yang diurus, lewat potongan bulan depan atau pengembalian dari karyawan.

**Staf HR**

9. Klik **Bayar** di pay run koreksi dengan cara **Manual**, supaya statusnya sesuai. Bila selisihnya dipotong bulan depan, catat sekarang di **Penyesuaian Slip Gaji**.

## 5. Aturan & Guardrail di Balik Layar

- **Slip yang sudah disahkan tidak diubah.** Koreksinya dokumen baru, jadi angka yang pernah dilihat karyawan tetap bisa dibuka.
- **Slip yang masih draf dihitung ulang sendiri** saat cutinya disetujui. Langkah di atas hanya untuk yang sudah divalidasi atau dibayar.
- **Pay run koreksi juga perlu persetujuan**, sama seperti pay run biasa.
- **Biarkan** menghapus tandanya tanpa mengubah gaji. Pakai hanya untuk cuti yang memang tidak memengaruhi gaji.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Berkas transfer bank memuat angka minus | Slip pembalikan ikut tertulis di berkasnya | Jangan unggah berkas itu. Pakai cara **Manual** dan transfer jumlah bersihnya |
| **Setel ke Draf** ditolak karena jurnal | HR tidak punya akses ke jurnal gajinya | Pakai **Perbarui Slip Gaji** |
| Slipnya tidak muncul di dashboard | Cutinya belum disetujui sampai tahap terakhir | Periksa status cutinya |
| Salah memilih **Hanya Balikkan** | Slip lama dibatalkan tanpa pengganti | Buat slip baru untuk karyawan itu di pay run yang sama, lalu periksa sebelum divalidasi |
| Sering terulang | Cuti disetujui setelah batas penggajian | Umumkan tanggal terakhir persetujuan cuti sebelum pay run dibuat |

## 7. Checklist Selesai dengan Benar

- [ ] Slip lama, pembalikan, dan slip baru tercatat, dan jumlah bersihnya sama dengan slip baru.
- [ ] Uang yang diterima karyawan sama dengan slip baru.
- [ ] Karyawan sudah diberi tahu sebab dan jumlah selisihnya.
