---
id: QCK-L1-01
title: "Periksa alat datang sebelum masuk stok"
summary: "Isi hasil pemeriksaan langsung dari penerimaannya, dan pisahkan unit yang gagal ke karantina supaya tidak terjual."
primary_role: teknisi-qc
related_roles: [gudang, purchasing]
department: "Teknik & Layanan"
level: L1
category: daily_ops
modules: [clickerp_quality, stock, clickerp_barcode_quality]
menu_paths:
  - "Inventaris ▸ Operasi ▸ Transfer ▸ Penerimaan"
  - "Mutu ▸ Kontrol ▸ Pemeriksaan Mutu"
  - "Mutu ▸ Kontrol ▸ Peringatan Mutu"
deep_links:
  - label: "Buka Peringatan Mutu"
    url: "/odoo/action-clickerp_quality.action_quality_alert"
    required_permissions: [clickerp_quality.group_quality_user, clickerp_roles.group_business_view, mrp.group_mrp_user, stock.group_stock_user]
tags: [mutu, pemeriksaan, karantina, gagal uji, penerimaan, qc]
required_permissions: [clickerp_quality.group_quality_user, stock.group_stock_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Mutu ▸ Kontrol ▸ Pemeriksaan Mutu, dengan saringan Belum Diperiksa."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_quality/models/integration.py
  - addons/clickerp_quality/models/quarantine.py
  - addons/clickerp_barcode_quality/models/service.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Teknisi QC, atau staf Gudang yang memeriksa |
| **Dibantu oleh** | Pembelian, bila barangnya perlu diklaim ke pemasok |
| **Dipakai saat** | Alat datang dan penerimaannya belum divalidasi |
| **Yang harus sudah ada** | Penerimaan berstatus Siap |
| **Hasil akhir** | Barang baik masuk stok, barang gagal masuk karantina |

## 2. Skenario Lapangan

Sales menunggu alatnya hari ini. Gudang menekan **Validasi**, tetapi ditolak karena pemeriksaan wajibnya belum diisi.

Tergoda, seseorang mengklik **Lulus** tanpa menyalakan alatnya. Seminggu kemudian pelanggan mengembalikannya karena layarnya mati.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Mutu ▸ Kontrol ▸ Pemeriksaan Mutu**. Daftarnya langsung menampilkan yang belum diperiksa.
2. Buka satu baris dan baca instruksinya.

Jangan mengklik **Lulus** atau **Gagal** pada pemeriksaan yang bukan milik latihan Anda.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka penerimaannya di **Inventaris ▸ Operasi ▸ Transfer ▸ Penerimaan**, lalu klik **Mutu Tertunda** di atas halamannya.
2. Buka satu pemeriksaan. Bila yang tampil tabel **Uji per Unit**, ikuti [cara mengukur 20 unit berseri](/help/QCK-L3-02), lalu lanjutkan ke langkah 4. Lakukan ujinya, lalu tulis temuannya di kolom catatan pemeriksa.
3. Klik **Lulus** atau **Gagal**. Ulangi sampai semua pemeriksaan selesai.
4. Kembali ke penerimaannya. Di tab **Operasi**, samakan **Kuantitas** dengan jumlah yang benar-benar datang.
5. Klik **Validasi**.
6. Bila ada yang gagal, jendela **Barang Gagal Pemeriksaan** terbuka. Isi **Yang Gagal**, lalu klik **Masukkan ke Karantina**.
7. Buka tombol **Peringatan** di pemeriksaan yang gagal, dan lengkapi masalahnya selagi barangnya masih di tangan Anda. Semua peringatan juga terkumpul di [Peringatan Mutu](/odoo/action-clickerp_quality.action_quality_alert).

> **Estafet ke Pembelian:** kirim nomor peringatan mutunya dan foto kerusakannya, supaya pemasok bisa segera dihubungi.

## 5. Aturan & Guardrail di Balik Layar

- **Pemeriksaan wajib menahan Validasi** sampai hasilnya diisi. Pesannya menyebut pemeriksaan mana yang tertinggal.
- **Unit yang gagal tidak terhitung siap jual.** Sisanya masuk stok seperti biasa, jadi satu unit rusak tidak menahan semuanya.
- **Petugas yang memindai bisa mengisinya di Barcode.** Daftarnya terbuka sendiri saat **Validasi** diklik, dan aturannya sama. Caranya ada di [Terima kiriman pemasok dengan memindai barcode](/help/GDG-L1-01).
- **Peringatan mutu dibuat sendiri** saat Anda mengklik **Gagal**.
- **Hasil ukur di luar toleransi tidak bisa diluluskan**, dan uji yang meminta foto harus ada fotonya.
- **Melepas barang dari karantina hanya oleh Manajer Mutu.** Begitu juga mengubah pemeriksaan wajib menjadi tidak wajib.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "… belum bisa divalidasi. Pemeriksaan mutu wajib yang belum dilakukan" | Ada pemeriksaan yang terlewat | Klik **Mutu Tertunda** dan selesaikan |
| Salah klik **Lulus** atau **Gagal** | Terburu-buru | Buka pemeriksaannya, lalu klik **Periksa Ulang** sebelum penerimaannya divalidasi |
| Sepuluh unit datang, hanya satu yang rusak | Satu pemeriksaan mewakili semua unit | Klik **Gagal**, lalu isi 1 di **Yang Gagal**. Sembilan sisanya tetap masuk stok. Pada tabel **Uji per Unit**, klik **Gagal** di baris unit itu saja |
| Alat ujinya sedang dipakai | Tidak ada alat untuk memeriksa | Biarkan penerimaannya belum divalidasi. Jangan meluluskan tanpa uji |
| Barang gagal ternyata masih baik | Uji pertama keliru | Minta Manajer Mutu melepasnya dari karantina |

## 7. Checklist Selesai dengan Benar

- [ ] Penerimaan berstatus **Selesai** dan tombol **Mutu Tertunda** sudah tidak ada.
- [ ] Unit yang gagal disimpan terpisah secara fisik dan diberi tanda.
- [ ] Setiap yang gagal punya peringatan mutu dengan penjelasan masalahnya.
