# Product Intelligence — Blueprint UI/UX

> Dokumen 7 dari 8. Status: **RANCANGAN**. Wireframe berupa sketsa teks (bukan desain final). Seluruh layar wajib mengikuti `docs/STANDAR_PANDUAN_PENGGUNA.md` (banner "Langkah Anda", penyorotan tombol/field, layar kosong, `help=`, form sendiri, galat yang menolong). Pola antarmuka memakai Odoo 20 + Owl 3 + tema ClickERP; komponen yang sudah ada dipakai ulang (banner panduan, `AddressInput`, Duplicate Radar, dialog Tanya AI, kanban/Gantt/pivot bawaan).

## 1. Prinsip pengalaman
| # | Prinsip | Wujud |
|---|---|---|
| U1 | **Selalu tahu langkah berikutnya** | Setiap rekaman menampilkan banner "Langkah Anda" menurut status & hak; tombol yang harus diklik berdenyut |
| U2 | **Status kelayakan terlihat di mana pun produk muncul** | *Badge eligibility* (🟢 Siap · 🟡 Bersyarat · 🔴 Diblokir · ⚪ Belum ada penawaran) konsisten di inquiry, penawaran, Product 360°, pencarian |
| U3 | **Alasan + tindakan, bukan sekadar penolakan** | Setiap blokir/peringatan memuat kode alasan, penjelasan awam, dan satu tombol tindakan ("Minta revalidasi") |
| U4 | **Rekomendasi dengan sumber** | Kartu "Disarankan" selalu menyebut alasan dan data sumber; AI hanya menyusun, manusia menekan |
| U5 | **Satu pandangan, banyak sumber** | Product 360° mengagregasi; tiap bagian menautkan ke pemilik datanya |
| U6 | **Beban kognitif rendah** | Maksimal 3 panduan sekaligus; bagian lanjutan dilipat; bahasa awam |
| U7 | **Aman dari salah klik** | Konfirmasi pada tindakan berisiko; undo bila ada padanan pembalik |
| U8 | **Konsisten** | Satu kamus istilah, satu set badge, satu pola ruang kerja |

## 2. Arsitektur informasi (menu)
```
Produk Intelijen
├─ Inquiry            : Ruang Kerja Inquiry · Semua Inquiry · Permintaan Tak Terpenuhi
├─ Sourcing           : Permintaan Discovery · Bangku Kerja Sourcing · Penawaran Pemasok · Pemasok & Produsen
├─ Produk             : Product 360° (daftar) · Kandidat · Spesifikasi (definisi) · Relasi
├─ Komersial          : Monitor Komersial · Versi Penawaran · Revalidasi · Persetujuan Komersial · Pengecualian
├─ Kreatif            : Papan Permintaan Kreatif · Pustaka Aset · Katalog & Brosur
├─ Konten             : Kalender Konten · Konten · Antrean Publikasi
├─ Kehadiran Digital  : Peta Kehadiran · Website · Publikasi · Pemeriksa Tautan
├─ Analitik           : Permintaan · Sourcing · Komersial · Konten · Kehadiran
└─ Konfigurasi        : Kebijakan Kelayakan · Matriks Persetujuan · Templat Tugas · Peran
```
Menu tampil menurut peran (Sales tidak melihat Sourcing/Biaya). **Beranda PI** (halaman awal aplikasi) = "Inbox Saya" (§3) + rekomendasi.

## 3. Beranda "Inbox Saya" (per peran)
Satu layar yang menjawab "apa yang harus saya kerjakan hari ini?".
```
┌ Selamat pagi, Dewi (Purchasing) ─────────────────────────────────────────────────────────────┐
│ ① Perlu tindakan Anda (7)                                         [Lihat semua]                │
│   🔴 Kutipan Supplier A untuk 3 produk habis H-3 → Minta kutipan terbaru           [Mulai]     │
│   🟠 2 Discovery menunggu (tenggat besok) · Inquiry PT Maju (Rp 480 jt)             [Buka]      │
│   🟡 Persetujuan biaya menunggu Finance 2 hari                                      [Ingatkan]  │
│ ② Disarankan sistem (alasan di bawah tiap kartu)                                              │
│   💡 Produk "Anemometer X" diminta 6× bulan ini, belum tersedia → buka Discovery gabungan      │
│      Sumber: 6 baris inquiry · 4 pelanggan · 30 hari terakhir                      [Buat]      │
│ ③ Ringkas: Produk diblokir 4 · Revalidasi berjalan 9 · Dampak penawaran 2                      │
└────────────────────────────────────────────────────────────────────────────────────────────────┘
```
Kartu ① = tugas/persetujuan/peringatan (dari `project.task`, permintaan persetujuan, Insight); ② = rekomendasi berbasis aturan/analitik; ③ = angka klik-tembus.

## 4. Ruang Kerja Inquiry (Marketing/Sales)
Tujuan: dari permintaan mentah menjadi penawaran sah tanpa berpindah-pindah layar.
```
┌ INQ-0142 · Asal: Pelanggan (Lead: LD-0377) · PT Maju Jaya · Prioritas Tinggi · PIC: Rina · Tenggat 15 Jan ┐
│ Kanal: WhatsApp (dicatat manual) · Status: Menganalisis                                              │
│ ┌ Langkah Anda ─────────────────────────────────────────────────────────────────────────────────┐ │
│ │ 2 dari 3 produk siap. Produk 3 belum ada → [Minta Discovery]. Lalu [Buat Penawaran dari yang Siap].│ │
│ └───────────────────────────────────────────────────────────────────────────────────────────────┘ │
│ KEBUTUHAN (kiri)                         │ PENCOCOKAN & KELAYAKAN (kanan)                           │
│ 1 "Anemometer 0-60 m/s, IP65"  Qty 10    │ ● Testo-425    skor 94  🟢 Siap  ·  Rp 4,2 jt  s.d. 31 Jan │
│    Anggaran Rp 5 jt · Tenggat 15 Jan     │   alasan: rentang & IP cocok · aksesori sering: probe, kabel│
│    [+ Persyaratan: rentang≥60 · IP≥65]   │ ○ Kimo-AM 100  skor 81  🟡 Bersyarat: stok belum dikonfirmasi│
│ 2 "Data logger suhu −40..85 °C" Qty 5    │   klausa: Subject to availability              [Pilih]   │
│ 3 "Gas detector H2S portable"  Qty 3     │ — tidak ada kecocokan di atas 60%   [Cari alternatif] [Minta Discovery]│
│ Lampiran (2) · Riwayat · Percakapan      │ Alternatif/aksesori/ suku cadang (tab)                      │
└──────────────────────────────────────────────────────────────────────────────────────────────────┘
```
**Dua asal inquiry:** *Pelanggan* (tautan ke lead; tombol **Penawaran Cepat** untuk baris yang layak) dan *Internal* (pemohon, departemen, tujuan — mis. "Cek harga terbaru"; tombol penawaran pelanggan disembunyikan, diganti **Bagikan hasil** ke pemohon). Dari **form Lead CRM** ditambahkan tombol *Buat Inquiry* dan *Penawaran Cepat* dengan banner "Langkah Anda" ("Produk belum dicek? Klik Buat Inquiry. Produk sudah layak? Klik Penawaran Cepat").
**Perilaku kunci:**
- Badge eligibility dari `check_offer_eligibility(context=crm)`; produk 🔴 tampil tetapi tombol **Pilih** diganti **"Minta revalidasi"** dengan alasan.
- Baris **tidak otomatis selesai**: status baris berubah menjadi `quoted` hanya setelah penawaran terbit lolos Eligibility; chip "belum diperiksa komersial" bila produk dipilih tapi penawaran belum diterbitkan.
- **Pencocokan menyimpan alasan** (bukan kotak hitam). Tombol "Ubah kecocokan" meminta alasan.
- **Satu inquiry banyak produk / satu produk banyak inquiry:** tab "Inquiry lain untuk produk ini" memperlihatkan permintaan serupa dan menawarkan menggabungkan Discovery.
- Panel kanan memiliki ikon "Tanya AI" (jelaskan perbedaan dua kandidat; ringkas lampiran) — hanya baca/usul.
- **Duplicate Radar** (sudah ada) saat memilih pelanggan; deteksi inquiry mirip yang terbuka.
**Permintaan Tak Terpenuhi** (analitik): daftar produk diminta-namun-tak-ada, diurutkan frekuensi × nilai, dengan tombol "Buka Discovery".

## 5. Bangku Kerja Sourcing (Purchasing)
```
┌ Discovery DSC-031 · "Gas detector H2S portable" · 3 inquiry terkait · Tenggat 12 Jan ───────────────┐
│ Langkah Anda: 2 kutipan sudah masuk. Verifikasi pemasok B (baru) lalu bandingkan. [Verifikasi Pemasok B]│
│ PERBANDINGAN                    Kandidat A (Supplier 1)   Kandidat B (Supplier 2 · BARU)  Kandidat C   │
│ Produsen / Model                 Dräger X-am 2500          RAE MultiRAE                    —            │
│ Spesifikasi cocok (dari 6)       6/6 ✔                     5/6 ⚠ (IP kurang)               4/6 ✘        │
│ Harga beli (kurs 15.850)         USD 780                   USD 705                         USD 640      │
│ Biaya mendarat / unit            Rp 14,8 jt                Rp 13,6 jt                      Rp 12,5 jt   │
│ MOQ · Lead time · Garansi        1 · 21 h · 24 bln         3 · 35 h · 12 bln               5 · 60 h · 6 │
│ Kutipan berlaku s.d.             31 Jan ✔ (H-20)           15 Jan ⚠ (H-4)                  —            │
│ Kinerja pemasok / Risiko         94% · rendah              belum ada · sedang              —            │
│ ► Rekomendasi sistem: A. Alasan: satu-satunya yang memenuhi 6/6 spesifikasi, kutipan cukup lama,      │
│   total biaya +9% dari B namun garansi 2×. [Mulai Verifikasi Teknis A] [Ubah pilihan…]                 │
└────────────────────────────────────────────────────────────────────────────────────────────────────┘
```
- Matriks dihasilkan dari `pi.supplier.quotation.line` + `pi.cost.analysis` + spesifikasi; sel yang berbahaya diwarnai dan dijelaskan.
- **Analisis biaya** (panel terbuka dari sel biaya): kurs & sumbernya, freight, bea, PPN impor, PPh 22, biaya lain, validitas biaya; peringatan **drift kurs** terhadap asumsi.
- **Lampiran** kutipan (PDF) dapat dibaca AI untuk mengisi baris (hasil berstatus "draf — periksa"), tidak pernah otomatis disahkan.
- Tombol berurutan: `Verifikasi Pemasok → Verifikasi Teknis → Susun Versi Penawaran → Ajukan Persetujuan` (satu langkah aktif sekali; yang lain terkunci dengan alasan).

## 6. Product 360° (Digital Dossier)
Bukan formulir panjang; **halaman ringkasan + tab**, tiap bagian milik modul sumbernya.
```
┌ Anemometer Testo-425 · SKU AN-425 · Merek Testo · Model 0560 4251 · Kategori: Instrumen Ukur > Aliran udara ┐
│ [Status Master: ACTIVE]  [Kelayakan: 🟢 SIAP s.d. 31 Jan 2027, H-19]  [Kesiapan: 82]  Pemilik: Budi        │
│ ┌ Langkah Anda / Disarankan ────────────────────────────────────────────────────────────────────────┐ │
│ │ ⚠ Sertifikat kalibrasi berakhir 28 Feb. 💡 Kutipan Supplier A berakhir 20 Jan (H-8): minta kutipan baru.│ │
│ │ [Minta kutipan] [Perbarui sertifikat] [Lihat penyebab skor 82]                                   │ │
│ └───────────────────────────────────────────────────────────────────────────────────────────────┘ │
│ Tab: Ringkasan · Teknis · Pemasok & Biaya · Komersial · Pemasaran · Digital · Operasional · Linimasa       │
```
| Tab | Isi (sumber) | Tindakan |
|---|---|---|
| **Ringkasan** | identitas, status, kelayakan + 3 alasan teratas, kesiapan + 3 penyebab, rekomendasi | langkah berikutnya |
| **Teknis** | spesifikasi terstruktur (`pi.product.spec`), parameter ukur, kondisi operasi, aksesori, kompatibilitas, dokumen (datasheet/manual/sertifikat + validitas) | lengkapi, verifikasi |
| **Pemasok & Biaya** | pemasok/distributor, kutipan (versi, validitas), riwayat harga beli (grafik), kinerja pemasok — *tersembunyi bagi peran tanpa hak biaya* | minta kutipan, bandingkan |
| **Komersial** | versi aktif (harga, margin, garansi, lead time, MOQ, availability), **timeline validitas 8 jenis**, riwayat versi & persetujuan, pengecualian, penawaran pelanggan terdampak | ajukan revisi, revalidasi |
| **Pemasaran** | gambar, brosur, video, copy, keunggulan, aplikasi, FAQ, konten edukasi (aset & konten tertaut) | buat permintaan kreatif |
| **Digital** | **semua website tempat dipublikasikan + URL**, status, terakhir diperbarui, versi konten, SEO, performa | publikasi/ubah |
| **Operasional** | inquiry terkait (banyak), tugas lintas departemen, penawaran/pesanan, tiket masalah | buka |
| **Linimasa** | semua peristiwa & keputusan (`pi.decision`, perubahan, publikasi) berurutan | audit |
**Relasi produk** (panel samping): aksesori, suku cadang, konsumabel, alternatif, pelengkap; tombol "Tambah relasi" + saran AI (bukan otomatis).
**Aturan tampilan:** Sales melihat harga jual, garansi, lead time, klausa; **tidak** melihat harga beli/margin. Timeline validitas adalah gambar batang waktu dengan penanda "hari ini" dan segmen warna (valid/expiring/expired).

## 7. Versi Penawaran & Revalidasi (Purchasing/Finance/Management)
**Editor versi (form sendiri):** header status & stepper `Draf → Ditinjau → Disetujui → Aktif`; kartu validitas (selling price, product offer, special terms, cost, quotation) dengan kontrol tanggal berzona perusahaan dan penjelasan "berlaku sampai 31 Jan 2027 pukul 23:59 WIB"; bagian margin (otomatis, hanya baca) dengan lampu terhadap lantai; garansi **terpisah** dari validitas; perbandingan dengan versi sebelumnya (diff harga/margin/garansi/ketentuan).
```
Langkah Anda: Versi 4 (draf) berbeda dari V3: harga +6,2%, margin 27% → 24%, garansi sama.
Butuh persetujuan: Biaya (Finance) → Harga (Pricing Approver, margin <25%).   [Ajukan Persetujuan]
```
**Antrean Revalidasi:** tabel produk yang perlu revalidasi diurutkan menurut *urgensi* = hari tersisa × nilai inquiry/penawaran terbuka; kolom "Penyebab" (kutipan habis / harga habis / dokumen / dasar biaya berubah) dan tombol aksi langsung; filter per penanggung jawab.

## 8. Monitor Komersial (dasbor)
Panel (definisi metrik di Spec §15): Harga jual kedaluwarsa · Kutipan mendekati habis · Produk diblokir · Perlu revalidasi · Persetujuan tertunda · Dokumen wajib kedaluwarsa · Perubahan harga pemasok · Perubahan margin · Penawaran pelanggan terdampak · Pengecualian dipakai.
```
┌ Monitor Komersial · diperbarui 08:15 WIB ───────────────────────────────────────────────────────────┐
│ [🔴 Diblokir 12] [🟠 Habis ≤7 hari 9] [🟡 Habis ≤30 hari 31] [Persetujuan menunggu 5 · tertua 3 hari] │
│ Tren pelanggaran (30 hari): ▂▁▁▁▃▁▁  ·  Pengecualian dipakai: 2 (naik dari 0)  ← perlu tinjauan         │
│ ▼ Daftar prioritas (urut urgensi) — klik untuk membuka produk/ tindakan                                  │
└──────────────────────────────────────────────────────────────────────────────────────────────────┘
```
Setiap panel: definisi (ikon ?), waktu hitung, filter perusahaan/kategori/penanggung jawab, ekspor. **Skor kesiapan** tampil sebagai kolom pendukung, selalu bersama badge kelayakan.

## 9. Penawaran Penjualan (perubahan pada layar Sales yang ada)
| Elemen | Perilaku |
|---|---|
| **Pemilih produk** | hanya produk **siap/bersyarat** tampil; produk diblokir muncul abu-abu (opsional) dengan alasan; tidak dapat dipilih |
| **Baris penawaran** | chip klausa wajib bila bersyarat ("Subject to availability"); harga default dari versi; peringatan bila di bawah lantai |
| **Banner panduan** | "Penawaran ini berlaku sampai 31 Jan (batas dari masa berlaku harga). Klik **Kirim** untuk membekukan snapshot." |
| **Kirim** | membuat snapshot; menampilkan nomor revisi snapshot |
| **Tab Snapshot** | baca-saja; diff dengan data produk terkini ("harga pemasok naik 8% — [Tinjau dampak]") |
| **Kolom Dampak** | `pi.quote.impact` terbuka: tindakan "Tetap hormati / Amandemen / Batalkan" dengan alasan wajib |
| **Galat penegakan** | contoh teks: "Produk **Testo-425** tidak dapat ditawarkan: harga jual berakhir 31 Jan 23:59 WIB (R05). Klik **Minta revalidasi** agar Purchasing menyiapkan versi baru." |
| **Pengecualian** | tombol "Ajukan pengecualian" (hanya untuk persyaratan yang boleh di-override; alasan wajib) |

## 10. Studio Komunikasi Pemasaran
**Papan Permintaan Kreatif** (kanban): kolom `Baru · Brief Siap · Produksi · Review · Revisi · Disetujui · Terkirim`; kartu menampilkan jenis (grafis/foto/video/brosur-katalog/copy), produk, tenggat, **penghalang** ("menunggu persetujuan harga" bila materi ber-harga), jumlah putaran revisi.
**Brief terstruktur** (form): audiens, pesan utama, klaim (dengan sumber dan status verifikasi), larangan, referensi, saluran, aset sumber, format. Sistem **menandai ketergantungan** otomatis: kata "harga/diskon/garansi" atau penyisipan harga ⇒ ketergantungan komersial.
**Pustaka Aset (DAM):** galeri dengan filter produk/jenis/status; kartu aset: pratinjau, versi (riwayat & pemulihan), hak guna (+ tanggal), produk terkait (banyak), status kreatif, **lencana "ber-harga: bergantung versi V4"**; aset kedaluwarsa otomatis `retired` (bersama alasan).
**Review:** halaman perbandingan versi (A/B), komentar pada area gambar/halaman, tombol Setujui/Revisi (dengan wajib komentar), alur sampai N putaran lalu eskalasi.
**Katalog & Brosur:** pilih produk → templat → sistem memeriksa kelayakan tiap produk dan menyematkan versi penawaran; ringkas "3 produk dikecualikan karena diblokir"; tanggal berlaku katalog = minimum validitas.

## 11. Konten & Publikasi
**Kalender Konten:** bulan/minggu dengan jalur per website; kartu konten dengan status berwarna, penulis, tenggat; tarik-lepas penjadwalan; ikon ⚠ pada konten yang `update_needed` (sumber berubah).
**Ruang tulis konten:** panel samping "Fakta produk" (spesifikasi terkini, revisi, aplikasi) — mengutip sumber dan menandai klaim; panel "Ide" dari Product Knowledge Base ("Cara kerja", "Aplikasi industri", "Perbandingan dengan X", "Perawatan", "Aksesori & suku cadang") dengan tombol **Buat dari ide** (draf; AI membantu menyusun kerangka, penulis menyunting).
**Review & publikasi:** daftar antrean tugas publikasi; saat jadwal tiba sistem memeriksa ulang versi sumber/penawaran/aset; jika tidak lolos tampil alasan dan tombol "Perbarui konten".
**Kualitas SEO:** pemeriksa judul/deskripsi/slug/gambar; bukan penghalang kecuali kebijakan.

## 12. Peta Kehadiran Digital
```
Produk × Website (matriks)         site-A   site-B   site-C   blog
Testo-425                           ✔ 12 Jan ✔ 12 Jan  —       ✔ artikel
Kimo-AM 100                         ⚠ usang   —        —        —
Gas detector X                      ❌ tautan rusak (HTTP 404)  — ...
```
- Klik sel → riwayat publikasi, URL, versi konten, SEO, status HTTP, aksi (perbarui, unpublish).
- **Cakupan** (target per produk vs aktual), **konten usang**, **tautan rusak** (diperiksa terjadwal), **produk belum dipublikasikan di situs target** sebagai rekomendasi.
- Halaman **Website** (registri): URL dasar, jenis CMS, kesehatan, kebijakan publikasi, daftar produk terpetakan.

## 13. Persetujuan (kotak masuk)
Satu "Kotak Persetujuan" untuk seluruh kategori PI: kartu menampilkan **bukti** yang perlu dilihat penyetuju (harga, margin vs lantai, validitas, perbandingan versi, risiko, kinerja pemasok) dan tombol **Setujui/Tolak/Minta revisi** (alasan wajib untuk tolak/revisi). SoD ditegakkan: pemohon tidak melihat tombol setuju atas permintaannya. Banner: "Anda penyetuju ke-1 dari 2. Setelah Anda menyetujui, permintaan diteruskan ke Finance."

## 14. Rekomendasi & Insight PI (aturan awal yang akan didaftarkan)
| Kode | Kondisi | Tingkat | Tindakan |
|---|---|---|---|
| `pi_validity_expiring` | validitas ≤ H-14 | warning (H-7 critical) | buka antrean revalidasi |
| `pi_products_blocked` | produk `active` dengan hasil `blocked` | critical | buka monitor |
| `pi_unmatched_demand` | produk diminta ≥ N kali, tak tersedia | info/warning | buat Discovery gabungan |
| `pi_quote_impact` | `pi.quote.impact` terbuka | warning | tinjau dampak |
| `pi_pending_approvals` | persetujuan > SLA | warning | ingatkan/eskalasi |
| `pi_dossier_incomplete` | skor dossier < 60 pada produk laris | info | lengkapi |
| `pi_content_stale` | konten `update_needed` | info | perbarui |
| `pi_publication_broken` | tautan rusak | warning | perbaiki |
| `pi_exception_spike` | pengecualian meningkat | warning | tinjau penyalahgunaan |
| `pi_event_dead` | penangan peristiwa `dead` | critical | periksa |
Semua kartu: alasan, sumber data, tombol aksi (membuat tugas/menavigasi), "Tunda".

## 15. Aturan panduan (contoh isi `data/guide.xml` yang akan ditulis)
| Model | Kondisi | Judul banner | Penyorotan |
|---|---|---|---|
| `pi.offer.version` | `draft` | "Versi penawaran belum diajukan" | `action_submit` |
| `pi.offer.version` | `in_review` & penyetuju saya | "Menunggu keputusan Anda" | `action_approve,action_refuse` |
| `pi.offer.version` | `active` & H-14 | "Penawaran ini berakhir 14 hari lagi" | `action_request_revalidation` |
| `product.template` | `candidate` | "Kandidat belum dapat dijual atau dibeli" | `action_request_verification` |
| `pi.discovery.request` | `candidates_found` | "Bandingkan kandidat lalu verifikasi" | `action_open_comparison` |
| `pi.supplier.quotation` | `expiring` | "Kutipan segera berakhir" | `action_request_new_quotation` |
| `pi.creative.request` | `brief_ready` & ketergantungan harga | "Menunggu harga disetujui sebelum rilis" | — |
| `pi.content` | `update_needed` | "Sumber informasi berubah — perbarui konten" | `action_open_editor` |
| `pi.publication` | `broken` | "Tautan tidak dapat dibuka" | `action_recheck` |
| `pi.offer.exception` | `pending` | "Pengecualian hanya untuk satu penggunaan" | — |
Tiap model berstatus yang baru **wajib** punya aturan; ditegakkan tes standar.

## 16. Kata, label, dan pesan
- **Kamus:** "Kelayakan Penawaran" (bukan "status produk"); "Versi Penawaran"; "Masa Berlaku Harga Jual"; "Garansi" (selalu terpisah); "Revalidasi"; "Dikecualikan" (bukan "bypass").
- **Pola pesan penolakan:** *Apa yang terjadi → mengapa (kode) → apa yang bisa dilakukan sekarang.*
- **Zona waktu:** semua tanggal berlaku ditampilkan dengan zona ("31 Jan 2027 23:59 WIB").
- **Mata uang:** nilai selalu bersama mata uang; kurs & sumber ditampilkan pada analisis biaya.
- **Informasi sensitif:** harga beli & margin disamarkan ("•••") bagi yang tak berhak, bukan dihilangkan tanpa penjelasan.

## 17. Aksesibilitas, responsif, dan kinerja
Kontras ≥ AA pada badge; badge tidak hanya warna (ikon + teks); navigasi papan ketik pada ruang kerja; layar utama dapat dipakai pada tablet; tabel lebar punya kolom opsional. Anggaran kinerja (target awal, perlu pengukuran): daftar produk 50 baris < 1,5 dtk; evaluasi kelayakan 200 baris < 2 dtk; Product 360° < 2 dtk dengan pemuatan tab malas.

## 18. Hal yang belum dapat diverifikasi
Sketsa belum diuji dengan pengguna; terbukti-tidaknya penerimaan akan dinilai pada setiap fase roadmap melalui uji manual di browser (container tanpa browser) dan masukan pengguna awal. Penyorotan tombol hanya bekerja untuk tombol bernama (bukan tombol berID aksi numerik) — desain form PI harus memakai tombol bernama.
