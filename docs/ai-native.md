# ClickERP AI-Native: Analitik, Prakiraan & Agen

Modul `clickerp_ai_native` (branch `feat/ai-native`) melengkapi asisten AI (`clickerp_ai`), Insight (`clickerp_insights`) dan Persetujuan (`clickerp_approvals`) agar ClickERP **menganalisis, merekomendasikan, dan mengeksekusi** — bukan hanya mencatat. Semua dihitung lokal (Python murni, tanpa numpy/internet).

## 1. Lapisan
| Lapisan | Isi | Dimana |
|---|---|---|
| Statistik | median/MAD, skor-z kokoh, regresi tren, indeks musiman, EWMA, jangkauan stok | `services/stats.py` |
| Anomali yang belajar | 5 detektor + umpan balik | `models/anomaly.py` |
| Prakiraan | deret waktu generik, arus kas mingguan, profil bayar pelanggan, jangkauan stok | `models/forecast.py` |
| Asisten AI | 6 alat baru: `forecast_series`, `forecast_cashflow`, `stock_cover`, `payment_profile`, `list_anomalies`, `propose_plan` | `forecast.py`, `agent.py` |
| Insight proaktif | `anomalies_open`, `cashflow_risk`, `stockout_risk`, `payment_risk`, `agent_plans_waiting` + Langganan (`subs_exception`, `subs_churn_risk`), Alamat, Dedupe | `models/insight_rules.py` |
| Agen | paket tindakan (satu persetujuan) + kebijakan otonomi terbatas | `models/agent.py` |
| Tanya AI | tombol "Tanya AI" di form ±29 model bisnis | `models/ask.py`, `static/src/ask_ai.js` |

## 2. Deteksi anomali
Detektor: nilai tagihan vendor janggal (vs riwayat mitra), harga beli naik (vs riwayat produk), diskon penjualan tak wajar, lonjakan beban akun bulanan, dugaan tagihan ganda. Skor = skor-z kokoh (median/MAD); ambang bawaan 3,5 (`clickerp_ai_native.z_threshold`), jendela periksa 30 hari (`.recent_days`).
**Belajar:** "Bukan Anomali" membisukan kelompok (mitra/produk/akun) 90 hari dan menaikkan ambang jenis itu (+0,25 per koreksi bersih, maks +1,5); "Konfirmasi" menahan kenaikan. Pemindaian berjalan harian (cron) atau lewat server action "Pindai Anomali Sekarang". Hasil hanya terlihat oleh grup **Analis**.

## 3. Prakiraan
- **Deret waktu** (`forecast_series`): tren linear, ditambah pola musiman bila ≥ 2 siklus data; keluaran memuat metode, jumlah data, dan galat dalam-sampel — AI diminta menyebut keyakinan, bukan menyatakannya pasti.
- **Arus kas** (`forecast_cashflow`): saldo kas/bank + faktur terbuka (tanggal bayar diperkirakan = jatuh tempo + kebiasaan bayar pelanggan bila ≥ 3 faktur lunas, jika tidak median semua pelanggan) − tagihan vendor (tepat jatuh tempo). Mengembalikan minggu pertama saldo negatif dan "keyakinan penerimaan".
- **Jangkauan stok** (`stock_cover`): laju keluar 12 minggu (EWMA + tren naik) → hari cukup vs lead time (`clickerp_ai_native.lead_days`, bawaan 14) + saran jumlah pesan (lead + 30 hari).

## 4. Agen
### Paket tindakan
Tool `propose_plan` (maks 20 langkah: create/write/method pada daftar putih) → **satu kartu persetujuan** di chat. Dijalankan berurutan dalam **satu transaksi**: bila satu langkah gagal, semuanya dibatalkan. Langkah konfirmasi pesanan dan posting faktur dapat dibatalkan lewat tombol **Batalkan** (Agen ▸ Paket Tindakan).
### Kebijakan otonomi (Kebijakan Agen)
Skenario: konfirmasi penawaran kecil (pelanggan tanpa tunggakan), posting tagihan vendor bersih (tanpa duplikat/anomali), setujui pembelian kecil, validasi pengiriman/penerimaan terpenuhi penuh. Mode:
- **Mati** (bawaan)
- **Usulkan paket**: agen menyiapkan paket yang menunggu persetujuan pemilik (tidak menumpuk)
- **Otomatis (terbatas)**: langkah dijalankan sendiri

**Pagar keselamatan mode otomatis (semuanya wajib):**
1. Saklar global `clickerp_agent.auto_enabled` harus True (bawaan False).
2. Dijalankan dengan hak **pengguna layanan** internal non-administrator, bukan Pengelola Agen — tanpa `sudo`; aturan rekaman, gerbang persetujuan, dan hak akses berlaku. Beri pengguna layanan grup yang cukup (mis. "Melihat semua dokumen penjualan").
3. Hanya metode daftar putih AI; batas nominal per rekaman, maks rekaman per eksekusi, batas langkah per hari.
4. Setiap eksekusi tercatat sebagai paket "dijalankan otomatis" + log audit (`agent_auto`) dan dapat dibatalkan bila punya padanan pembalik.
5. Langkah yang hasilnya tidak sesuai harapan (mis. status akhir) dibatalkan, bukan dibiarkan setengah jalan.

## 5. Izin
Grup **Analis** (otomatis dimiliki Akuntan, Manajer Penjualan, Manajer Pembelian) membaca anomali/kebijakan; **Pengelola Agen** (peran "Administrator ClickERP") mengelola kebijakan dan membatalkan paket. Aturan perusahaan di `ir.access.csv`.

## 6. Pengujian
36 tes modul (statistik, 5 detektor, pembelajaran umpan balik, prakiraan, profil bayar, arus kas, jangkauan stok, alat AI & akses, paket sukses/gagal/batalkan, kebijakan mode usulan/otomatis, batas harian, hak pengguna layanan) dan seluruh regresi ClickERP (634 tes, 0 gagal).

## 7. Batas yang diketahui (jujur)
- Prakiraan statistik sederhana (tren + musiman); belum ARIMA/ML dan tidak memperhitungkan promosi atau kejadian khusus. Arus kas mengabaikan pajak, gaji terjadwal, dan pembelian yang belum ditagih.
- Detektor memakai riwayat apa adanya: data < 5 titik tidak diuji; mata uang campuran pada harga beli dipisah per mata uang.
- Antarmuka (kartu paket di chat, daftar Anomali/Kebijakan, tombol "Tanya AI") **belum diverifikasi di browser** (lihat checklist di bawah).
- "Mempelajari pola bisnis" saat ini: kebiasaan bayar pelanggan, kebiasaan harga/diskon, dan umpan balik anomali. Belum ada pembelajaran model lintas modul.

## 8. Checklist uji manual
1. Muat ulang (Ctrl+Shift+R); menu **AI** menampilkan Paket Tindakan, Anomali, Kebijakan Agen.
2. Buka form pesanan penjualan ▸ ikon Tindakan ▸ **Tanya AI** → dialog chat terbuka dengan perintah awal.
3. Chat: "prakirakan arus kas 8 minggu" dan "produk apa yang berisiko habis" memanggil alatnya dan menjawab dengan angka.
4. Chat: minta "konfirmasi penawaran A dan B sekaligus" → muncul satu kartu paket; Setujui → keduanya terkonfirmasi.
5. Agen ▸ Kebijakan Agen: buat kebijakan mode "Usulkan", klik **Jalankan Sekarang** → paket muncul di Paket Tindakan; mode otomatis menampilkan peringatan saklar global.
6. Anomali: **Bukan Anomali** menurunkan item dari daftar terbuka; Insight (ikon lonceng) menampilkan "anomali menunggu tinjauan".
