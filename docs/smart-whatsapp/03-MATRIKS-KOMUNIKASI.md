# 03. Matriks Kebutuhan Komunikasi

Kembali ke [ringkasan](README.md). Keputusan yang berlaku: [K1–K15](README.md#keputusan-pemilik-k1k15).

## Cara membaca

- **Mode**: **M** = manual, pengguna menekan kirim. **S** = sistem menyiapkan, pengguna menyetujui. **O** = otomatis bila aturannya diaktifkan. Semua otomasi **mati secara bawaan**. Ketiganya sama dengan tingkat 1, 2, dan 3 pada [otomasi](05-DESAIN-MODUL-DAN-TEMPLATE.md).
- **Jenis**: **T** = transaksional, **N** = negosiasi, **P** = promosi. STOP promosi hanya menahan P; STOP semua pesan menahan ketiganya (K5).
- **Tahap**: lihat [roadmap](07-ROADMAP.md).
- **Izin** menyebut peran yang biasa mengirim. Hak sebenarnya adalah irisan tiga sumbu: dokumen, izin nomor, dan cakupan nomor (K14).
- Variabel `penerima.nama`, `perusahaan.nama`, `pengirim.nama`, dan `tautan` tersedia di semua templat, jadi tidak diulang.

## Nomor pengirim per jenis dokumen (K3)

| Jenis nomor | Dokumen bawaan | Jenis pesan bawaan |
|---|---|---|
| `sales_user` | Penawaran dan pesanan, prospek, kontak | Negosiasi, transaksional |
| `cs_shared` | Penawaran dan pesanan, prospek, kontak, dokumen lain | Negosiasi, transaksional |
| `finance` | Faktur | Transaksional |
| `hr` | Rekrutmen dan karyawan | Transaksional |
| `system_erp` | Ditentukan admin | Transaksional; promosi bila dinyalakan |

Admin bisa mengubah cakupan setiap nomor. Faktur tidak bisa dikirim lewat nomor sales kecuali cakupannya sengaja dibuka.

## 1. Penjualan dan CRM

| Pesan | Pemicu | Penerima | Variabel | Tautan | Mode | Jenis | Izin | Tahap |
|---|---|---|---|---|---|---|---|---|
| Sapaan prospek | Lead baru | Kontak lead | judul, sales | – | M | N | Penjualan | 3 |
| Lanjutan setelah rapat | Aktivitas rapat selesai | Kontak lead | tanggal rapat, langkah berikut | – | S | T | Penjualan | 3 |
| **Penawaran harga** | Draf atau terkirim | Pelanggan | nomor, total, berlaku sampai | Penawaran | M | N | Penjualan | **1** |
| **Ringkasan penawaran** | Idem | Pelanggan | nomor, jumlah barang, total, ringkasan baris | Penawaran | M | N | Penjualan | **1** |
| **Pengingat masa berlaku** | N hari sebelum `validity_date`, belum disetujui | Pelanggan | nomor, sisa hari | Penawaran | M, lalu O | N | Penjualan | **1**, O di 4 |
| **Konfirmasi pesanan** | `_action_confirm` | Pelanggan | nomor, total, perkiraan kirim | Pesanan | M, lalu O | T | Penjualan | **1**, O di 4 |
| Perpanjangan langganan | N hari sebelum berakhir | Pelanggan | paket, tanggal, nilai | Pesanan | O | T | Penjualan | 4 |
| Gagal bayar langganan | `action_mark_payment_failed` | Pelanggan | paket, faktur | Faktur | S | T | Penjualan | 4 |
| Permintaan ulasan | N hari setelah pengiriman | Pelanggan | pesanan | Survei | O | P | Penjualan | 5 |

## 2. Keuangan

| Pesan | Pemicu | Penerima | Variabel | Tautan | Mode | Jenis | Izin | Tahap |
|---|---|---|---|---|---|---|---|---|
| **Kirim invoice** | Faktur terbit | Pelanggan | nomor, total, jatuh tempo | Faktur | M | T | Penagihan | **1** |
| **Pengingat jatuh tempo** | N hari sebelum atau sesudah | Pelanggan | nomor, sisa tagihan, hari terlambat | Faktur | M, lalu O | T | Penagihan | **1**, O di 4 |
| Tindak lanjut piutang | `_clickerp_execute_level` | Kontak penagihan | total piutang, jumlah faktur, tingkat | Faktur tertua | S/O | T | Akuntan | 4 |
| **Terima kasih, pembayaran diterima** | `_invoice_paid_hook` | Pelanggan | nomor, jumlah | Faktur | M, lalu O | T | Penagihan | **1**, O di 4 |
| Permintaan dokumen pendukung | Tagihan kurang lengkap | Pemasok | nomor, dokumen yang diminta | Unggah berkas | M | T | Akuntan | 3 |
| Pembayaran dikirim | Batch terkirim | Pemasok | nomor, jumlah, tanggal | – | S | T | Akuntan | 4 |
| Bukti potong terbit | `action_issue` | Pemasok | nomor, masa pajak | Menunggu tautan aman | M | T | Akuntan | 6 |

## 3. Pembelian

| Pesan | Pemicu | Penerima | Variabel | Tautan | Mode | Jenis | Izin | Tahap |
|---|---|---|---|---|---|---|---|---|
| Permintaan penawaran | RFQ draf atau terkirim | Pemasok | nomor, batas waktu, jumlah barang | RFQ | M | T | Pembelian | 3 |
| Pesanan pembelian | PO disetujui | Pemasok | nomor, tanggal terima | PO | M/S | T | Pembelian | 3 |
| Minta konfirmasi | PO belum `acknowledged` | Pemasok | nomor, tanggal terima | Konfirmasi | S/O | T | Pembelian | 4 |
| Pengingat pengiriman | N hari sebelum `date_planned` | Pemasok | nomor, tanggal | PO | O | T | Pembelian | 4 |
| Status penerimaan | `receipt_status` berubah | Pemasok | nomor, diterima sebagian atau penuh | PO | S | T | Gudang | 4 |
| Penawaran pemasok segera berakhir | Status `expiring` | Pemasok | produk, tanggal | – | S | T | Sourcing | 4 |
| Klaim mutu | Peringatan mutu | Pemasok | produk, nomor, masalah | Berkas | M | T | Mutu | 3 |

## 4. Gudang dan pengiriman

| Pesan | Pemicu | Penerima | Variabel | Tautan | Mode | Jenis | Izin | Tahap |
|---|---|---|---|---|---|---|---|---|
| Pesanan disiapkan | Picking `assigned` | Pelanggan | pesanan, jadwal | Pesanan | O | T | Gudang | 4 |
| Barang siap diambil | Ambil di tempat, siap | Pelanggan | pesanan, lokasi, jam | Pesanan | S/O | T | Gudang | 4 |
| Barang dikirim | `_action_done` keluar | Pelanggan | pesanan, tanggal | Pesanan | M, lalu O | T | Gudang | 3, O di 4 |
| Nomor resi | Resi diisi | Pelanggan | kurir, resi | Lacak | O | T | Gudang | 4, perlu `stock_delivery` |
| Pengiriman tertunda | Jadwal lewat | Pelanggan | pesanan, jadwal baru | Pesanan | S | T | Gudang | 4 |

## 5. HR dan rekrutmen

| Pesan | Pemicu | Penerima | Variabel | Tautan | Mode | Jenis | Izin | Tahap |
|---|---|---|---|---|---|---|---|---|
| Bagikan lowongan | Lowongan terbit | Kandidat | posisi, lokasi | Lowongan | M | P | Rekrutmen | 3 |
| Lamaran diterima | Lamaran baru | Pelamar | posisi | – | O | T | Rekrutmen | 4 |
| Undangan wawancara | Rapat dibuat dari lamaran | Pelamar | posisi, waktu, lokasi, pewawancara | Jadwal | M/S | T | Rekrutmen | 3 |
| Konfirmasi atau ubah jadwal | Rapat berubah | Pelamar | waktu lama, waktu baru | Jadwal | S | T | Rekrutmen | 3 |
| Status proses | Tahap berubah | Pelamar | posisi, tahap | – | S | T | Rekrutmen | 3 |
| Penerimaan | Tahap diterima | Pelamar | posisi, tanggal mulai | Tanda tangan | M | T | Rekrutmen | 3 |
| Tidak lanjut | Ditolak | Pelamar | posisi | – | S, tidak pernah O | T | Rekrutmen | 3 |
| Kelengkapan dokumen | Diterima, berkas kurang | Pelamar | daftar dokumen | Unggah berkas | M/O | T | Rekrutmen | 3 |
| Slip gaji tersedia | Slip dibayar | Karyawan | periode saja | Masuk ERP | O | T | Payroll | 6 |
| Status cuti | Disetujui atau ditolak | Karyawan | tanggal, status | Masuk ERP | O | T | SDM | 6 |
| Penilaian kinerja | Dimulai | Karyawan, atasan | periode, batas waktu | Masuk ERP | O | T | SDM | 6 |

Pesan rekrutmen tidak memuat alasan penolakan, nilai tes, atau gaji.

## 6. Layanan, proyek, janji temu

| Pesan | Pemicu | Penerima | Variabel | Tautan | Mode | Jenis | Izin | Tahap |
|---|---|---|---|---|---|---|---|---|
| Tiket diterima | Tiket baru | Pelanggan | nomor, judul | – | O | T | Agen | 4 |
| Butuh informasi | Tahap menunggu pelanggan | Pelanggan | nomor, pertanyaan | – | M | T | Agen | 3 |
| Tiket selesai | Tahap selesai | Pelanggan | nomor | – | S/O | T | Agen | 4 |
| Minta penilaian | Setelah selesai | Pelanggan | nomor | Halaman konfirmasi baru | O | T | Agen | 4, setelah perbaikan |
| Jadwal kunjungan | Tugas lapangan dijadwalkan | Pelanggan | waktu, teknisi, alamat | – | S/O | T | Layanan | 4 |
| Teknisi berangkat | Tombol navigasi | Pelanggan | teknisi | – | M | T | Teknisi | 3 |
| Janji temu dikonfirmasi | `action_confirm` | Pemesan | waktu, tempat | Janji temu | O | T | Janji temu | 4 |
| Pengingat janji temu | `_cron_reminders` | Pemesan | waktu, tempat | Janji temu | O | T | Janji temu | 4 |
| Janji temu batal | Batal atau ditolak | Pemesan | waktu | Pesan ulang | O | T | Janji temu | 4 |
| Perkembangan proyek | Tahap tugas berubah | Pelanggan | tugas, tahap | Tugas | M | T | Proyek | 3 |

## 7. Dokumen, tanda tangan, persetujuan

| Pesan | Pemicu | Penerima | Variabel | Tautan | Mode | Jenis | Izin | Tahap |
|---|---|---|---|---|---|---|---|---|
| Undangan tanda tangan | `_send_signer_mail` | Penandatangan | dokumen, batas waktu | Tautan pribadi | M/O | T | Sign | 3 |
| Pengingat tanda tangan | `_cron_expire_and_remind` | Belum menandatangani | dokumen, sisa hari | Tautan pribadi | O | T | Sign | 4 |
| Dokumen selesai | `_clickerp_on_signed` | Semua pihak | dokumen | – | O | T | Sign | 4 |
| Bagikan berkas atau artikel | Manual | Siapa saja | nama | Berbagi | M | T | Dokumen | 3 |
| Menunggu persetujuan | Baris persetujuan aktif | Penyetuju | judul, pemohon | Masuk ERP | O | T | – | 6 |
| Hasil persetujuan | `_finish` | Pemohon | judul, hasil | Masuk ERP | O | T | – | 6 |
| Jadwal kerja terbit | `action_publish` | Karyawan | periode, jumlah slot | Masuk ERP | S | T | Planning | 6 |

Kode OTP tanda tangan **tetap lewat email**. Nomor tak resmi bisa terputus kapan saja, dan kode verifikasi menuntut kepastian.

## 8. Product Intelligence dan pemasaran

| Pesan | Pemicu | Penerima | Variabel | Tautan | Mode | Jenis | Izin | Tahap |
|---|---|---|---|---|---|---|---|---|
| Inquiry diterima | Inquiry baru | Pelanggan | nomor | – | M/O | T | Inquiry | 3 |
| Minta rincian inquiry | Data kurang | Pelanggan | daftar pertanyaan | – | M | T | Inquiry | 3 |
| Produk ditemukan | Status cocok | Pelanggan | nama produk | Penawaran | M | T | Inquiry | 3 |
| Permintaan ke pemasok | Permintaan pencarian | Calon pemasok | kebutuhan, jumlah, batas waktu | – | M | T | Sourcing | 3 |
| Katalog baru | `action_release` | Pelanggan setuju | judul | Berbagi | Massal | P | Pemasaran | 5 |
| Kampanye bercabang | Aktivitas WA | Peserta setuju | sesuai kampanye | Terlacak | O | P | Pemasaran | 5 |

## 9. Modul baru

Setiap modul yang memakai `mail.thread` dan punya kontak langsung mendapat tombol WhatsApp dengan variabel umum. Untuk templat, tautan, dan pemicu yang lebih tepat, modul mendaftarkan konteksnya sendiri. Caranya ada di [desain modul](05-DESAIN-MODUL-DAN-TEMPLATE.md).
