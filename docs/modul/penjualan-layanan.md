# Penjualan, Pemasaran, dan Layanan

Mengelola hubungan pelanggan setelah kontak pertama: langganan, kampanye, tiket, janji temu, dan pekerjaan lapangan.

[← Kembali ke README](../../README.md) · [Semua dokumen](../README.md)

| Modul | Kegunaan |
|---|---|
| [Langganan](#langganan) | Penjualan berulang dengan penagihan otomatis. |
| [Otomasi pemasaran](#otomasi-pemasaran) | Kampanye bercabang yang berjalan sendiri menurut perilaku pelanggan. |
| [Helpdesk](#helpdesk) | Tiket dukungan dengan target layanan (SLA). |
| [Layanan lapangan](#layanan-lapangan) | Pekerjaan di lokasi pelanggan, dari jadwal sampai tagihan. |
| [Janji temu](#janji-temu) | Halaman publik untuk memesan waktu bertemu. |

## Langganan

`clickerp_subscriptions` — Penjualan berulang dengan penagihan otomatis.

**Letak:** Langganan ▸ Langganan · Langganan ▸ Laporan

**Cara memakai**

1. Buat penawaran dan pilih plan berulangnya.
2. Konfirmasi; langganan mulai berjalan dan ditagih tiap periode.
3. Gunakan **Perpanjang**, **Upsell**, **Jeda**, atau **Tutup Langganan** sesuai kebutuhan.

**Kemampuan**

- Penagihan dan penutupan otomatis
- Alasan berhenti berlangganan
- Laporan MRR, ARR, retensi, dan churn

**Batasan saat ini**

- Pembayaran otomatis dengan kartu tersimpan dan layanan mandiri penuh di portal belum tersedia.

## Otomasi pemasaran

`clickerp_marketing_automation` — Kampanye bercabang yang berjalan sendiri menurut perilaku pelanggan.

**Letak:** Otomasi Pemasaran ▸ Kampanye · Otomasi Pemasaran ▸ Pelaporan

**Cara memakai**

1. Mulai dari **Muat Templat**, atau rancang alur sendiri.
2. Klik **Tes** untuk mencoba pada satu peserta.
3. Klik **Mulai**, lalu pantau peserta dan statistiknya.

**Kemampuan**

- Pemicu filter, tanggal, hari jadi, manual, webhook, dan peristiwa
- Email, SMS, kupon, dan percabangan If/Else
- Pelacakan buka, klik, dan balasan

**Batasan saat ini**

- Pengiriman WhatsApp dan pemicu kunjungan halaman belum tersedia.
- Templat berkupon membutuhkan hak Penjualan.

## Helpdesk

`clickerp_helpdesk` — Tiket dukungan dengan target layanan (SLA).

**Letak:** Helpdesk ▸ Tiket · Helpdesk ▸ Konfigurasi

**Cara memakai**

1. Buat tim, tahap, dan kebijakan SLA.
2. Tiket masuk lewat email, formulir web, portal, atau dibuat manual.
3. Tangani, balas dari catatan tiket, lalu klik **Tutup Tiket**.

**Kemampuan**

- Penugasan bergiliran, seimbang, atau menurut keahlian
- Rating pelanggan dan penggabungan tiket
- Klasifikasi tiket dan draf balasan dengan bantuan AI

**Batasan saat ini**

- Cuti petugas belum diperhitungkan saat penugasan.
- Live chat dan pemisahan tiket belum tersedia.

## Layanan lapangan

`clickerp_field_service` — Pekerjaan di lokasi pelanggan, dari jadwal sampai tagihan.

**Letak:** Layanan Lapangan ▸ Tugas · Layanan Lapangan ▸ Rute Hari Ini

**Cara memakai**

1. Buat tugas, atau buat dari tiket Helpdesk.
2. Di lokasi: **Mulai Timer**, catat material, dan isi lembar kerja.
3. Minta tanda tangan pelanggan, lalu klik **Tandai Selesai** dan **Buat Pesanan/Faktur**.

**Kemampuan**

- Lembar kerja bertemplat
- Material dan jam kerja menjadi pesanan
- Tautan navigasi dan rute harian

**Batasan saat ini**

- Rute ditampilkan sebagai daftar, belum di atas peta.
- Laporan kerja berformat HTML, belum PDF.

## Janji temu

`clickerp_appointment` — Halaman publik untuk memesan waktu bertemu.

**Letak:** Janji Temu ▸ Janji Temu · Janji Temu ▸ Pemesanan

**Cara memakai**

1. Buat jenis janji temu: jadwal, durasi, dan kapasitasnya.
2. Klik **Publikasikan**, lalu bagikan tautannya.
3. Konfirmasi pesanan yang masuk; acara kalender dibuat otomatis.

**Kemampuan**

- Pengguna atau sumber daya dengan kapasitas
- Pertanyaan untuk pemesan dan pengingat email
- Peluang CRM dari pemesanan

**Batasan saat ini**

- Pembayaran di muka, SMS, dan sinkronisasi kalender luar belum tersedia.
