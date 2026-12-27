## 1. Kartu Identitas

| | |
|---|---|
| **Diputuskan oleh** | Manajer Penjualan atau Direksi yang menjadi penyetuju |
| **Dibantu oleh** | Keuangan, untuk riwayat penagihannya |
| **Dijalankan oleh** | Sales pemilik pelanggan |
| **Dipakai saat** | Pelanggan yang fakturnya lewat jatuh tempo meminta penawaran baru |
| **Hasil akhir** | Pesanan baru jalan setelah tunggakannya lunas atau ada uang muka |

## 2. Skenario Lapangan

Pelanggan lama meminta barang lagi. Sales senang dan langsung mengirimnya. Dua bulan kemudian tunggakannya berlipat, karena faktur lamanya juga belum dibayar.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Insights ▸ Rekomendasi**, klik **Tim saya**, lalu ketik "menunggak" di kotak **Cari**.
2. Buka satu rekomendasi. Di dalamnya ada nomor penawaran dan jumlah tunggakannya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Insights ▸ Rekomendasi**, klik **Tim saya**, lalu cari "menunggak".
2. Tanyakan kepada Keuangan apakah uangnya sudah masuk tetapi belum dicatat, atau ada faktur yang dipersoalkan.
3. Putuskan syaratnya: lunasi dulu, uang muka penuh, atau tetap seperti biasa karena ada alasannya.
4. Bila diperketat, buka kontaknya di **CRM ▸ Penjualan ▸ Pelanggan**, tab **Sales & Purchase**. Pilih termin **Kontan**, tandai **DP Khusus Pelanggan Ini**, lalu isi **DP Standar Pelanggan** 100%. Tulis alasannya di catatan kontak.
5. Bila sales mengajukan syarat yang lebih longgar, buka **Penjualan ▸ Order ▸ Pengajuan Syarat Khusus**. Baca **Piutang Belum Lunas** dan **Sudah Lewat Jatuh Tempo**, lalu putuskan. Menolak wajib mengisi **Catatan Keputusan**.
6. Setelah tunggakannya lunas, kembalikan termin dan uang mukanya ke standar umum.

> **Estafet ke Sales:** sampaikan syaratnya sebelum penawarannya dikirim. Pelanggan lebih mudah menerima syarat baru daripada pesanan yang tiba-tiba berhenti.

## 5. Aturan & Guardrail di Balik Layar

- **Rekomendasi hanya mengingatkan.** Yang membuat penawaran menunggu persetujuan adalah standar khusus di kontaknya.
- **Standar khusus langsung mengenai penawaran draf yang sudah ada**, dan penawaran baru otomatis memakai terminnya. Penawaran yang sudah dikirim tidak ikut berubah, jadi bicarakan langsung dengan salesnya.
- **Hanya penyetuju yang melihat angka piutang** di pengajuan. Sales melihat statusnya, bukan jumlahnya.
- **Sales tidak bisa mengubah standar pelanggan.** Kelonggaran untuk satu penawaran diajukan dari penawarannya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Rekomendasinya muncul, padahal pelanggan sudah membayar | Pembayarannya belum dicatat | Minta Keuangan mencatatnya, lalu periksa lagi |
| Daftar **Milik saya** kosong | Rekomendasinya ditujukan ke sales pemilik penawaran | Pilih **Tim saya** |
| Pelanggan yang sudah lunas masih diminta uang muka penuh | Standar khususnya belum dikembalikan | Hapus tanda **DP Khusus Pelanggan Ini** dan pilih lagi termin standarnya |
| Pesanan mendesak untuk rumah sakit atau produksi yang berhenti | Barangnya lebih penting daripada tagihannya | Setujui satu penawaran itu saja, dan tulis alasannya di **Catatan Keputusan** |

## 7. Checklist Selesai dengan Benar

- [ ] Keuangan sudah memastikan tunggakannya memang belum dibayar.
- [ ] Syarat barunya tertulis di penawaran, bukan hanya disampaikan lewat telepon.
- [ ] Ada tanggal untuk memeriksa lagi standar khusus pelanggan itu.
