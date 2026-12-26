## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Karyawan atau Staf SDM yang mengajukan |
| **Dibantu oleh** | Manajer SDM atau Manajer Keuangan, untuk memeriksa |
| **Dipakai saat** | Karyawan pindah bank atau nomor rekeningnya salah |
| **Yang harus sudah ada** | Nama bank, nomor, dan nama pemilik rekeningnya |
| **Hasil akhir** | Gaji berikutnya masuk ke rekening baru yang sudah dicocokkan |

## 2. Skenario Lapangan

Bagian SDM menerima pesan dari nomor yang mengaku karyawan: rekeningnya sudah ganti. Nomornya langsung diubah menjelang gajian.

Karyawan yang sebenarnya tidak pernah mengirim pesan itu, dan gajinya terkirim ke orang lain.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kepegawaian Saya**, lalu klik **Ganti Rekening Gaji** di kartu **Data Diri**.
2. Perhatikan **Rekening Sekarang**: nomornya hanya tampil empat angka terakhir.

Tutup tanpa menyimpan bila hanya berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Karyawan** membuka **Kepegawaian Saya**, lalu mengklik **Ganti Rekening Gaji**.
2. Isi nama bank dan nomor rekening barunya. Lampirkan buktinya bila ada, lalu klik **Ajukan**.
3. **Pemeriksa** membuka pengajuannya dari pemberitahuan atau dari **Karyawan ▸ Berkas dan Aset ▸ Perubahan Rekening**.
4. Klik ikon mata untuk melihat nomornya. Hubungi karyawannya lewat nomor yang sudah dikenal, lalu cocokkan.
5. Klik **Setujui**. Untuk menolak, isi **Alasan Ditolak**, lalu klik **Tolak**.

> **Estafet ke Penggajian:** setelah disetujui, rekening di data karyawan langsung berganti dan dipakai pay run berikutnya.

## 5. Aturan & Guardrail di Balik Layar

- **Pengaju dan pemilik rekening tidak bisa menyetujui**, walaupun ia Manajer SDM atau Manajer Keuangan.
- **Rekening lama tetap dipakai** selama pengajuannya belum disetujui.
- **Setiap nomor yang dibuka tercatat** di Jejak Akses.
- **Aturannya bisa disesuaikan** di **Kebijakan SDM**, tab **Rekening**: siapa yang memeriksa, dan apakah bukti rekening wajib.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pengajuannya tidak bisa dikirim | Belum ada orang lain yang boleh memeriksa | Tambahkan pemeriksanya di Kebijakan SDM |
| Karyawan merasa tidak mengajukan | Akunnya mungkin dipakai orang lain | Tolak pengajuannya, lalu minta Administrator mengganti sandi akunnya |
| File transfer sudah dibuat dengan rekening lama | Persetujuannya terlambat | Beri tahu Keuangan sebelum berkasnya diunggah ke bank |

## 7. Checklist Selesai dengan Benar

- [ ] Karyawannya sudah dihubungi lewat nomor yang dikenal.
- [ ] Status pengajuannya **Disetujui** atau **Ditolak**, tidak menggantung sampai hari gajian.
- [ ] Rekening di data karyawan sudah yang baru.
