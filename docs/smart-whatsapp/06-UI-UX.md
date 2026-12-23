# 06. Desain Antarmuka

Kembali ke [ringkasan](README.md). Bagian 2–4 menjelaskan layar yang sudah dibangun; bagian 5–8 sketsa tahap berikutnya. Keputusan yang berlaku: [K1–K15](README.md#keputusan-pemilik-k1k15).

## 1. Prinsip

1. Pengguna melihat **pesan akhir**, bukan kode variabel.
2. Penerima selalu terlihat sebelum tombol Kirim.
3. Satu tombol utama per layar.
4. Status memakai ikon dan teks, tidak hanya warna.
5. Setiap hambatan menyebut cara memperbaikinya.

## 2. Tombol pada dokumen

Penawaran dan Faktur mendapat **Kirim WA** di kepala dokumen, dan lencana **WA (N)** bila sudah ada pesan. Tidak ada isian baru di dokumen.

## 3. Jendela kirim

```text
┌─ Kirim WhatsApp ─────────────────────────────────────────────┐
│ ⚠ Anda mengirim atas nama Rina Wulandari (delegasi).         │
│ Dari Nomor  WA Rina (+62811…)     Template  Barang Indent    │
│ Penerima    Kafe Senja            Gaya      ● Ramah ○ Resmi  │
│ Nomor       +6281234567899        Jenis     Negosiasi        │
│ [●] Tautan Aman   [ ] Lampirkan PDF                          │
│ ┌ Isi pesan ─────────────────┐ ┌ Pratinjau ────────────────┐ │
│ │ Halo Kafe Senja, berikut…  │ │ Halo Kafe Senja, berikut… │ │
│ └────────────────────────────┘ └───────────────────────────┘ │
│ [Kirim]  [Batal]                                             │
└──────────────────────────────────────────────────────────────┘
```

| Keadaan | Tampilan |
|---|---|
| Nomor departemen dipakai sebagai cadangan | Pita kuning yang menyebut nomornya |
| Mengirim sebagai pengganti | Pita kuning dengan nama PJ |
| Tidak ada nomor yang lolos 3 sumbu | Kirim terkunci; sebabnya disebut: dokumen, izin nomor, atau cakupan |
| STOP, nomor salah, variabel kosong | Kirim terkunci dengan cara memperbaikinya |
| Pelanggan sedang ditangani staf | Kirim terkunci sampai **Tetap Kirim** dinyalakan |
| Data kurang meyakinkan | Lencana **Perlu dicek** |
| Mode uji coba | Pita biru; tombolnya menjadi **Catat Uji Coba** |

Teks yang sudah diubah pengguna tidak ditimpa saat templat atau gaya diganti. Layar menawarkan **Pakai Teks Template**.

## 4. Riwayat pada dokumen

Lencana **WA (N)** membuka kartu per pesan: waktu, status, *Dikirim oleh … atas nama …*, nomor pengirim dan penerima, isi, jumlah tautan dibuka, ringkasan balasan, dan **Buka Thread di OmniCRM**. Bila ada beberapa kontak dengan nomor sama, pemilihnya muncul di kartu itu.

## 5. Pustaka templat (sketsa)

```text
┌─ Templat WhatsApp ──────────────────────────────── [Baru] ───┐
│ [🔍 Cari nama atau isi…            ]  Modul ▾  Fungsi ▾       │
│                                                              │
│ Penjualan                                                    │
│ ┌──────────────────────────┐ ┌──────────────────────────┐    │
│ │ ★ Penawaran harga        │ │ Pengingat masa berlaku   │    │
│ │ Penawaran · Transaksional│ │ Pengingat · Transaksional│    │
│ │ "Terima kasih atas…"     │ │ "Penawaran S00042 akan…" │    │
│ │ Dipakai 48 kali    [⋯]   │ │ Dipakai 12 kali    [⋯]   │    │
│ └──────────────────────────┘ └──────────────────────────┘    │
│ Keuangan                                                     │
│ …                                                            │
└──────────────────────────────────────────────────────────────┘
```

### Penyunting

```text
┌─ Penawaran harga ───────────────────── Versi 3 · [Simpan] ───┐
│ Tulis                          │ Pratinjau: S00042 ▾         │
│ ┌────────────────────────────┐ │ ┌─────────────────────────┐ │
│ │ Halo {{ sapaan }},         │ │ │ Halo Budi Santoso,      │ │
│ │ Berikut penawaran          │ │ │ Berikut penawaran       │ │
│ │ {{ nomor }} …              │ │ │ S00042 …                │ │
│ └────────────────────────────┘ │ └─────────────────────────┘ │
│ Sisipkan: [Nomor] [Total] [Berlaku sampai] [Tautan] [⋯]      │
│ ✓ Semua variabel dikenali · 312 karakter                     │
└──────────────────────────────────────────────────────────────┘
```

Variabel dimasukkan dengan klik. Salah ketik ditandai langsung dengan saran: "`nomr` tidak dikenal. Maksud Anda `nomor`?"

## 6. Kirim massal dari daftar (Tahap 5, belum dibangun)

Kirim ke banyak penerima saat ini lewat **Otomasi Pemasaran ▸ Muat Templat**.

```text
┌─ Kirim ke 120 pelanggan ─────────────────────────────────────┐
│ 1 Templat ──── 2 Periksa ──── 3 Kirim                        │
│                                                              │
│ ✓ 104 siap    ⚠ 9 tanpa nomor    ⚠ 4 berhenti    ⚠ 3 kembar  │
│                                                              │
│ Pratinjau 1 dari 104                             [‹]  [›]    │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ Halo Budi Santoso, …                                     │ │
│ └──────────────────────────────────────────────────────────┘ │
│ Perkiraan selesai: ±30 menit, di luar jam tenang             │
│ ⚠ Pengiriman massal meningkatkan risiko nomor diblokir.      │
│ [Kembali]                              [Ajukan persetujuan]  │
└──────────────────────────────────────────────────────────────┘
```

Perkiraan waktu dihitung dari jeda 8–25 detik, batas 200 per hari, dan jam tenang OmniCRM.

## 7. Panel ClickERP di percakapan OmniCRM (Tahap 2 / H3, ditunda K10)

```text
┌─ ClickERP ─────────────────────────────────┐
│ Budi Santoso · PT Maju Jaya                │
│ Pelanggan · ✓ Dikonfirmasi                 │
│ PJ akun: Sales B          [Tugaskan ke B]  │
│ Pertama dicatat: Marketing A · Mar 2026    │
│ Sumber: Pameran                            │
│ ⚠ Komplain terbuka: HD-0031                │
├────────────────────────────────────────────┤
│ [Ringkasan] [Transaksi] [Riwayat]          │
│ Penawaran S00042   Rp12.500.000            │
│   Terkirim · berlaku 2 hari lagi     [⋯]   │
│ Invoice INV/00042  sisa Rp4.000.000        │
│   Terlambat 5 hari    [Kirim pengingat]    │
├────────────────────────────────────────────┤
│ [+ Penawaran] [+ Tiket] [Tindakan lain ▾]  │
│ Diperbarui 10.42            Buka ClickERP ↗│
└────────────────────────────────────────────┘
```

Bila ada beberapa kandidat:

```text
┌─ Siapa ini? ───────────────────────────────┐
│ Nomor ini cocok dengan 2 kontak            │
│ ○ Budi Santoso · PT Maju Jaya              │
│   Nomor utama · PJ: Sales B                │
│ ○ Sari Dewi · PT Maju Jaya                 │
│   Nomor tambahan · PJ: Sales B             │
│ ○ Bukan keduanya                           │
│ ☐ Nomor ini dipakai bersama                │
│                        [Nanti] [Tautkan]   │
└────────────────────────────────────────────┘
```

| Keadaan | Tampilan |
|---|---|
| Tidak dikenal | "Belum ada di ClickERP" dengan *Buat lead* dan *Buat kontak*, terisi dari chat |
| CS belum menautkan akun | Ringkasan dasar dan *Hubungkan ClickERP* |
| Tidak berhak | Bagian itu tidak ditampilkan |
| ClickERP mati | "Data ERP belum bisa dimuat", dengan *Coba lagi* |

## 8. Riwayat PJ di ClickERP (H1)

Tab **Riwayat PJ** sudah ada di Kontak, Prospek, dan Penawaran. Isinya PJ sekarang, pencatat pertama, sumber lead, dan garis waktu perubahan. Sketsa berikut adalah profil hubungan lengkap untuk tahap lanjut.

```text
┌─ Hubungan · PT Maju Jaya ───────────────────────────────────────┐
│ Pertama dicatat   Marketing A · 3 Mar 2026 · Manual             │
│ Sumber asli       Pameran                                       │
│ Pemprospek awal   Marketing A · 10 Mar 2026                     │
│ PJ sekarang       Sales B · sejak 1 Jun 2026     [Riwayat PJ]   │
│                                                                 │
│ [Semua] [Penjualan] [Tagihan] [WhatsApp] [Layanan] [PJ]         │
│ Hari ini  09.12  Pelanggan membalas WhatsApp   Buka percakapan ↗│
│ Kemarin   14.03  Pengingat dikirim · Dibaca    INV/00042        │
│ 1 Jun     10.00  PJ berganti: A → B · Pembagian wilayah         │
└─────────────────────────────────────────────────────────────────┘
```

Nilai hasil perkiraan diberi label *Perkiraan*.

## 9. Menu

Aplikasi **WhatsApp** ada di kelompok *Komunikasi & Dokumen*. Yang tampil mengikuti hak:

| Peran | Menu |
|---|---|
| Pengelola WhatsApp | Log Pesan, Delegasi, Permintaan STOP, Konfigurasi |
| CS Ringkasan Terbatas | Ringkasan Dokumen |
| Manajer Penjualan | Delegasi |

Pengguna lain tidak memerlukan menu ini; mereka bekerja dari dokumennya.

## 10. Ponsel dan aksesibilitas

- Di layar kecil, jendela kirim menjadi satu halaman penuh dengan tombol Kirim menempel di bawah.
- Area sentuh minimal 44 piksel dan semua tindakan bisa dijalankan dengan papan ketik.
- Perubahan status diumumkan ke pembaca layar tanpa memindahkan fokus.
- Diuji pada tema terang dan gelap.
