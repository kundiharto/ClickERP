# Product Intelligence — Inti & Inquiry (implementasi pertama)

Modul: `clickerp_pi_core` (fondasi tipis, Fase 1A + 1B minimum) dan `clickerp_pi_inquiry` (Fase 2).
Rujukan: `docs/product-intelligence/`. Dokumen ini mencatat apa yang **benar-benar dibangun**; bila berbeda dari blueprint, lihat §6.

## 1. Yang dibangun
| Area | Isi |
|---|---|
| Produk | `pi_state` (kandidat → ditinjau → disetujui → aktif → dihentikan → arsip), blokir + alasan, produsen/merek/model/nomor part, pemilik, cache kelayakan, revisi spesifikasi. Kandidat/ditinjau tidak dapat dijual/dibeli |
| Penawaran | `pi.offer`, `pi.offer.version` (+ harga bertingkat); barang/jasa/langganan; versi terkunci sejak diajukan; satu versi aktif per penawaran; aktivasi atomik; sidik isi |
| Masa berlaku | `pi.validity`, 8 jenis; `valid_from` inklusif, `valid_until` eksklusif (UTC); mode akhir-hari-inklusif zona perusahaan; status dihitung dari waktu |
| Kelayakan | `pi.commercial.service` (satu pintu), R01–R15, `pi.eligibility.policy`, `.log`, `pi.decision` (hanya tambah) |
| Penegakan | kait `sale.order.line` create/write; parameter `clickerp_pi.enforcement_mode` = `observe` (bawaan) · `warn` · `enforce` |
| Peristiwa | outbox `clickerp.domain.event` + `.handled`, coba ulang, `dead` + Insight; pengingat H-30/14/7/1; cron tiap 15 & 5 menit |
| Peran | 12 grup "PI — …"; paket peran di `clickerp_roles`; harga beli/margin hanya grup biaya |
| AI | daftar tolak tulis untuk versi, masa berlaku, kebijakan, keputusan, verifikasi, peristiwa, approver, status persetujuan, blokir produk |
| Inquiry | `pi.inquiry` (asal pelanggan/internal), kanal berupa data, baris, persyaratan, kecocokan beralasan; lead dibuat otomatis setelah cek duplikat |
| Pencocokan | nomor part/SKU/barcode → merek/alias produsen → kemiripan teks (`pg_trgm`) → persyaratan; AI hanya lewat tombol "Usulan AI" |
| Penawaran Cepat | dari inquiry atau lead; hanya produk Siap/Bersyarat; tetap melewati kait penjualan; `quoted` setelah penawaran terbit dan lolos |

## 2. Menjalankan
- Parameter sistem: `clickerp_pi.enforcement_mode` (`observe`), `clickerp_pi.timezone` (`Asia/Jakarta`, dipakai selama zona perusahaan `UTC`/kosong), `clickerp_pi.legacy_deadline_days` (`90`, keputusan pemilik; tetap dapat diubah).
- Saat dipasang, produk yang sudah ada dan dapat dijual mendapat penawaran **data lama** (bersyarat, klausa "Harga dan ketersediaan akan dikonfirmasi ulang") sampai tenggat. Data produk tidak diubah. Proses dapat diulang tanpa duplikasi.
- Matriks persetujuan kosong: penyetuju = semua anggota **PI — Penyetuju Harga** selain pemohon, cukup satu. Harus ada minimal satu anggota yang bukan pemohon.
- **Jangan** mengaktifkan `enforce` sebelum matriks, peran, dan kebijakan kategori terisi (DK-07, DK-23) serta Fase 1C selesai.

## 3. Alur singkat
1. Purchasing: *Komersial ▸ Penawaran Komersial* → penawaran produk → versi (harga, biaya, masa berlaku) → **Ajukan Persetujuan**.
2. Penyetuju Harga: **Buka Persetujuan** → Setujui. Versi aktif otomatis bila sudah mulai berlaku.
3. Verifikator Teknis: verifikasi lulus (tanpa ini R03 memblokir).
4. Sales: dari lead → **Buat Inquiry** → **Cocokkan Produk** → **Pilih** → **Penawaran Cepat**.
5. Lead ganda: centang keduanya di daftar CRM, lalu pilih **Tindakan ▸ Gabung**. Inquiry, pesan, lampiran, jadwal, dan penawarannya berkumpul di lead yang tersisa.

## 4. Uji otomatis
Tag `clickerp_pi_core`, `clickerp_pi_inquiry`, dan `test_pi_e2e` (tag `clickerp_roles`).
Hasil 2026-12-22: pasang semua modul di DB kosong berhasil; 826 tes, 2 gagal (`clickerp_guide` · `TestEmptyHelp`, juga gagal di `master` pada DB kosong tanpa bahasa Indonesia).

Cacat lama yang ditemukan, belum diperbaiki:
- Konfirmasi penjualan barang oleh peran Staf Penjualan ditolak: `clickerp_quality` membaca titik mutu tanpa `sudo` (tes E2E mengonfirmasi lewat sistem).
- `clickerp_roles` gagal dipasang sendiri di DB kosong (panduan `guide_so_draft` memakai `plan_id` tanpa bergantung pada `clickerp_subscriptions`).
- Insight `purchase_approval` gagal pada DB kosong.
- Pemilik permintaan persetujuan dapat mengubah status baris penyetuju (versi penawaran tetap aman karena keputusan diperiksa terhadap pelaku).

## 5. Daftar uji manual UI
Jalankan sebagai pengguna berperan sesuai. Konsol peramban harus bebas galat merah.

**Dijalankan 2026-12-22** pada salinan DB dev (pengguna Administrator, peramban desktop): no. 1, 2, 3, 8 (tombol & banner lead), 9, 10, 12 (dari inquiry, sampai penawaran terbuat), 14 (tampilan kosong), sebagian 6 (form versi data lama). **Belum dijalankan:** 4, 5, 6 (persetujuan), 7, 11, 13, 15, lebar ponsel, tema gelap. Galat konsol yang muncul hanya pendaftaran service worker pada port uji.
Temuan: (a) menutup dialog baris dengan tombol ✕ tidak menyegarkan form inquiry — status dan banner baru berubah setelah dimuat ulang; (b) sesudah simpan pertama, banner "rekaman baru" tetap tampil sampai dimuat ulang.

| # | Langkah | Yang harus terlihat |
|---|---|---|
| 1 | Buka menu **Produk Intelijen** | ikon "PI"; submenu Inquiry, Produk, Komersial, Konfigurasi |
| 2 | *Produk ▸ Produk & Kelayakan* → buka produk lama | header statusbar Kandidat…Aktif, tombol **Periksa Kelayakan**, tab *Product Intelligence* |
| 3 | Klik **Periksa Kelayakan** pada produk lama | notifikasi "Bersyarat" dengan alasan LEGACY |
| 4 | *Produk ▸ Kandidat Produk* → Baru | banner "Kandidat belum dapat dijual atau dibeli"; tombol **Ajukan Tinjauan** berdenyut; "Sales"/"Purchase" mati |
| 5 | *Komersial ▸ Penawaran Komersial* → Baru → versi | banner "Versi penawaran belum diajukan"; **Ajukan Persetujuan** berdenyut; bagian *Biaya & margin* tidak tampil bagi peran Sales |
| 6 | Penyetuju membuka versi | banner "Menunggu keputusan Anda"; **Buka Persetujuan** → Setujui → status *Aktif* |
| 7 | *Komersial ▸ Masa Berlaku* | filter Segera berakhir/Berakhir; tanggal "sampai … 23:59 WIB" |
| 8 | Lead CRM → **Buat Inquiry** | banner lead; form inquiry terisi pelanggan |
| 9 | Inquiry baru tanpa pelanggan, ketik nama mirip | kartu **Duplicate Radar**; "Pakai data yang ada" mengisi pelanggan |
| 10 | Tab Kebutuhan → **Cocokkan Produk** → buka baris | daftar kecocokan berskor + alasan; **Pilih**; badge Kesiapan & Kelayakan |
| 11 | Baris tanpa produk → **Minta Discovery** | tugas di proyek "PI — Discovery Produk"; status inquiry *Mencari Sumber* |
| 12 | **Penawaran Cepat** (inquiry & lead) | penawaran terbuat; "Kirim/Tandai terkirim" mengubah inquiry menjadi *Sudah Ditawarkan* |
| 13 | Inquiry asal **Internal** | tidak ada tombol Penawaran Cepat; ada **Bagikan Hasil** |
| 14 | *Permintaan Tak Terpenuhi* | dikelompokkan Asal (Pelanggan/Internal); tampilan pivot |
| 15 | Penawaran biasa dengan produk tanpa penawaran | tidak ada penolakan; muncul di *Komersial ▸ Hasil Pengamatan* |

## 6. Perbedaan dari blueprint & asumsi kerja
| # | Hal | Penjelasan / usulan koreksi dokumen |
|---|---|---|
| 1 | Zona waktu | Di DB, `res.company.tz` berisi `UTC` (bawaan Odoo), bukan kosong. `UTC` dianggap belum diisi. Usul: Spec §3 menyebut ini |
| 2 | Status produk baru | Produk yang dibuat lewat jalur biasa berstatus `active` (tanpa penawaran = `no_offer`); `candidate` dibuat dari menu Kandidat. Dikonfirmasi pemilik. Membuat produk jalur biasa memerlukan izin `PI — Boleh Membuat Produk Jalur Biasa` (bawaan: Admin Produk; dapat diberikan ke peran/pengguna lain) |
| 3 | Verifikasi & jenis dokumen | `pi.verification` dan `pi.product.document.type` versi minimal ikut dibangun karena R03 dan R10 membutuhkannya |
| 4 | Memilih produk di inquiry | Hanya produk **diblokir** (keselamatan) yang ditolak. Produk yang penawarannya kedaluwarsa boleh dicatat (kelas *Perlu Revalidasi*) tetapi tidak dapat ditawarkan |
| 5 | Harga di bawah versi | Harga baris di bawah harga yang disetujui dihitung melanggar R14 |
| 6 | AI | Semua tulisan AI ke model PI ditolak, termasuk draf versi (Integration §6 mengizinkan draf) |
| 7 | `clickerp_roles` | Kini bergantung pada kedua modul PI (konvensi repo), berbeda dari saran "hindari mewajibkan" (Integration §5) |
| 8 | Langganan | Harga berulang disimpan di versi; belum tertaut ke plan `clickerp_subscriptions`; penagihan ulang belum dievaluasi khusus |
| 9 | UI | Ruang Kerja Inquiry memakai form/kanban standar (bukan dua panel Owl); belum ada "Inbox Saya", Product 360° hanya tab ringkas, antrean revalidasi = daftar masa berlaku berfilter (belum diurut menurut nilai) |
| 10 | Mode "Jam tertentu" | Kolom tanggal-jam tampil menurut zona pengguna (tersimpan UTC) |
| 11 | SoD | Hanya "pemohon ≠ penyetuju"; aturan ambang biaya≠harga menunggu matriks |

## 7. Belum dibangun (ditunda, sesuai lingkup)
Sinkron pricelist/`supplierinfo` & cermin `list_price`; snapshot penawaran & analisis dampak; kait kirim/konfirmasi/faktur manual/pricelist/portal khusus; pemeriksa konsistensi harian; `pi.offer.exception` (override); matriks `clickerp.approval.rule`; ~~sourcing & analisis biaya~~ (sudah dibangun: `docs/product-intelligence-sourcing.md`); dossier; kreatif; konten; konektor WhatsApp/CMS; uji konkurensi dua koneksi; uji kinerja 200 baris.

> Catatan penting: selama mode `enforce` belum diaktifkan, sistem **tidak menghalangi** penawaran yang melanggar — hanya mencatat. Kait saat ini juga hanya pada baris penjualan: penawaran yang berubah kedaluwarsa setelah baris dibuat belum diperiksa ulang saat kirim/konfirmasi.
