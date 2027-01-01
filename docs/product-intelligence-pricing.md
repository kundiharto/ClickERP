# Smart Pricing Engine (`clickerp_pi_pricing`)

Menghitung tiga jangkar harga (Lantai, Rekomendasi, Daftar) untuk tiap baris Inquiry, menjelaskan asalnya, dan menjaga konversi ke penawaran. Seluruhnya aturan dan SQL: **tidak ada pemanggilan AI**.

## 1. Pemetaan (Fase 0)

| Kebutuhan spesifikasi | Yang sudah ada | Keputusan |
|---|---|---|
| Inquiry, baris | `pi.inquiry`, `pi.inquiry.line` | Diperluas (kolom opsional saja) |
| Quotation | `pi.quote.builder` → `sale.order` | Diberi titik sambung harga dan gerbang |
| Harga jual yang sah | `pi.offer.version` (disetujui) | Tetap satu-satunya harga disetujui; menjadi **batas bawah** mesin |
| `landed_cost_sheets` | `pi.cost.analysis` (disetujui Finance) | Analisis tetap sumber utama; `pi.landed.cost.sheet` hanya pelengkap untuk biaya yang tidak lewat kutipan pemasok |
| Persetujuan | `clickerp.approval.request`, `pi.sourcing.approvable` | Dipakai ulang; `pi.price.override` tidak membuat mesin persetujuan baru |
| `pricing.view_cost_breakdown` | `clickerp_pi_core.group_pi_cost` | Dipakai langsung, tanpa grup kembar |
| `approve_override_l1` / `l2` | — | Grup baru; Penyetuju Harga (`group_pi_pricing_approver`) otomatis L2 |
| Tugas ke Purchasing | `pi.commercial.service.request_revalidation`, Discovery | Dipakai ulang (idempoten) |
| `{value, source, confidence}` | `clickerp.smartfill.mixin` (`zf_meta`) | Dipakai ulang, termasuk sorotan keyakinan rendah |
| Endpoint REST | Repo memakai metode model lewat RPC | Metode model (lihat §5) |


## 2. Cara harga dihitung
Semua angka adalah **DPP** (sebelum PPN) per satuan baris, dihitung dengan `Decimal`.

1. **Biaya aktif.** Dicari berurutan: dokumen biaya (kutipan yang disetujui, lembar biaya, versi penawaran; yang terbaru menang) → stok (FIFO/rata-rata) → kutipan pemasok → harga beli pemasok → biaya pada kartu produk. Biaya yang masih berlaku didahulukan.
2. **Penyangga.** Bagian mata uang asing dinilai pada kurs hari ini bila kurs naik (tidak turun bila kurs turun) lalu diberi penyangga kurs. Biaya yang tidak segar diberi penyangga tambahan.
3. **Biaya variabel** = biaya modal per bulan × hari termin / 30 + administrasi & komisi.
4. **Harga** = biaya / (1 − (margin + biaya variabel)). Ini rumus *margin*, bukan *markup*.
5. **Penyesuaian** dari Aturan (jumlah, pelanggan, prioritas, tambahan, dll.) dibatasi total naik/turunnya. Biaya tetap tidak pernah hilang karena diskon lain menang.
6. **Riwayat menang/kalah** ikut 30% dalam Rekomendasi bila minimal 3 pelanggan berbeda pernah membeli; bila kurang, layar menyebut "Data belum cukup".
7. **Batas bawah** = yang lebih tinggi antara Lantai mesin dan harga versi penawaran yang disetujui (keputusan pemilik, 22 Desember 2026). Produk tetap wajib punya versi penawaran yang berlaku.

Contoh acuan (diuji): HPP 10.000.000 + 200.000, variabel 2%, margin 15/25%, langkah 100.000 → Lantai 12.300.000, Rekomendasi 14.000.000, Daftar 15.400.000.

## 3. Status, override, dan gerbang

| Status baris | Arti |
|---|---|
| Siap | Biaya segar, harga tidak di bawah batas |
| Cek HPP | Harga dapat dipakai, tetapi biayanya mulai menua, usang, atau kurs bergeser → "Minta Re-confirm Purchasing" |
| Menunggu Sourcing | Biaya belum ada → "Minta Sourcing" |
| Perlu Persetujuan | Harga di bawah batas → "Ajukan Override Approval" |
| Override Disetujui | Harga di bawah batas sudah disetujui |

- Draf **selalu** dapat disimpan. Pemblokiran keras hanya saat membuat penawaran, dengan pesan per baris.
- Harga yang diketik sendiri (`manual`) tidak pernah ditimpa oleh hitungan ulang.
- Harga di bawah batas hanya diputuskan pemegang peran **Penyetuju Diskon**, berapa pun selisihnya. Bila ia sendiri yang mengajukan, atasan terdekatnya yang memegang peran sama yang memutuskan. Tanpa atasan seperti itu, ada tombol **Ajukan & Setujui**; riwayatnya ditandai *Disetujui Sendiri*, dan harga rugi atau tanpa biaya meminta konfirmasi dulu. Menolak wajib disertai alasan.
- Penyetujunya boleh menaikkan **Harga Disetujui** sebelum menyetujui. Harga itu langsung masuk ke barisnya, dan itulah batas terendah untuk penawarannya.
- Persetujuan gugur bila harga diturunkan lagi, jumlah, produk, satuan, atau pelanggan berubah, atau batas naik setelah biaya berubah.
- Setiap hitungan tercatat di **Log Perhitungan Harga**, yang tidak dapat diubah.

## 4. Siapa melihat apa
Penjualan melihat ketiga jangkar, batas, sumber biaya (nama dan umur), serta selisih. **Biaya, margin, laba, dan rincian persen** hanya dikirim server kepada pemegang *PI — Boleh Melihat Harga Beli & Margin*; `_public` di `models/service.py` adalah satu-satunya pintu keluar data ke layar.

## 5. API: RPC, bukan REST
Repo ini tidak memakai REST untuk layar internal, jadi tidak dibuat endpoint baru. Hak akses, perusahaan, dan bahasa mengikuti sesi pengguna.

| Kebutuhan spesifikasi | Metode |
|---|---|
| Hitung tanpa menyimpan (maks. 200 baris) | `pi.pricing.service.preview(payloads)` |
| Panel satu baris | `pi.inquiry.line.pricing_panel()` |
| Hitung ulang | `pi.inquiry.line.action_recalculate_price()`, `pi.inquiry.action_pricing_recalculate()` |
| Pakai jangkar / harga manual | `pi.inquiry.line.apply_price(kind, price)` |
| Ajukan override | `pi.inquiry.line.request_price_override(values)` |
| Setujui / tolak | `pi.price.override.decide(decision, note)` |
| Minta konfirmasi biaya | `pi.inquiry.line.request_cost_reconfirm()` |

## 6. Menyiapkan
1. **Komersial ▸ Profil Harga**: periksa angka bawaan (margin lantai 15%, target 25%, kenaikan daftar 10%, dll.). Angka itu **asumsi awal**, belum disahkan Finance.
2. Tunjuk penyetuju: beri peran *Penyetuju Diskon* di Pengaturan ▸ Pengguna. Tidak ada yang mendapatkannya otomatis, termasuk Administrator. Tanpa itu, pengajuan ditolak dengan pesan "Belum ada penyetuju".
3. Opsional: **Aturan Penyesuaian Harga** dan **Lembar Biaya Mendarat** (untuk biaya yang tidak lewat kutipan pemasok).
