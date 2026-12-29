---
id: SLP-L3-01
title: "Alat belum ada di daftar produk: Minta Discovery"
summary: "Catat kebutuhan yang belum ada di daftar produk, minta Pembelian mencarinya, dan pantau hasilnya dari Inquiry yang sama."
primary_role: sales-proyek
related_roles: [purchasing, teknisi-qc]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [clickerp_pi_inquiry, clickerp_pi_sourcing]
menu_paths:
  - "Produk Intelijen ▸ Inquiry ▸ Ruang Kerja Inquiry"
  - "Produk Intelijen ▸ Sourcing ▸ Permintaan Discovery"
deep_links:
  - label: "Buka Ruang Kerja Inquiry"
    url: "/odoo/action-clickerp_pi_inquiry.action_pi_workspace"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Pembelian: buka Permintaan Discovery"
    url: "/odoo/action-clickerp_pi_sourcing.action_pi_discovery"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [discovery, barang langka, sourcing, inquiry, produk baru]
required_permissions: [clickerp_pi_core.group_pi_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Inquiry baru dengan satu kebutuhan yang namanya tidak ada di daftar produk."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Cocokkan Produk", "Mulai Cari", "Kandidat Ditemukan", "Tidak Bisa Dipenuhi"]
evidence_files:
  - addons/clickerp_pi_sourcing/models/discovery.py
  - addons/clickerp_pi_inquiry/models/inquiry.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales Proyek | Menulis kebutuhan yang jelas dan meminta pencarian |
| Staf Pembelian | Mencari sumber dan menutup permintaannya |
| Teknisi | Memastikan spesifikasi kandidatnya cocok |

**Dipakai saat** barang yang diminta pelanggan belum ada di daftar produk. **Hasil akhirnya** ada kandidat yang bisa ditawarkan, atau jawaban tertulis bahwa barangnya tidak bisa dipenuhi.

## 2. Skenario Lapangan

Pelanggan proyek meminta alat uji yang jarang dijual. Sales bertanya di grup chat, dua orang menjawab "nanti dicari", lalu tidak ada kabar.

Dua minggu kemudian sales lain menanyakan barang yang sama. Tidak ada yang tahu apakah pernah dicari.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Produk Intelijen ▸ Inquiry ▸ Ruang Kerja Inquiry**, lalu buat Inquiry untuk pelanggan contoh.
2. Tulis satu kebutuhan yang pasti tidak ada, misalnya alat uji dengan rentang ukur yang tidak lazim.
3. Ikuti langkah di bawah. Untuk bagian Pembelian, masuk dengan akun Pembelian.

## 4. Langkah Penyelesaian & Titik Estafet

**Sales Proyek**

1. Di Inquiry, tulis kebutuhannya di kolom **Diminta**: jenis alat, rentang ukur, ketelitian, standar yang dipakai, dan jumlahnya.
2. Klik **Cocokkan Produk**. Periksa dulu apakah ada produk yang sebenarnya cocok.
3. Bila tidak ada, klik **Minta Discovery** di baris itu.

> **Estafet ke Pembelian:** permintaannya muncul di **Permintaan Discovery** beserta nomornya. Bila ada batas waktu tender, sampaikan juga.

**Staf Pembelian**

4. Buka permintaannya, lalu klik **Mulai Cari**.
5. Bila ada kandidat, catat di tab **Kandidat & Perbandingan**; yang belum terdaftar dibuat dengan **Buat Kandidat**. Lalu klik **Kandidat Ditemukan**. Teknisi memeriksa spesifikasinya sebelum permintaan diselesaikan.
6. Bila tidak ada, isi **Catatan Hasil** dengan sebabnya, lalu klik **Tidak Bisa Dipenuhi**.

> **Estafet ke Sales Proyek:** penanggung jawab Inquiry mendapat satu aktivitas berisi hasilnya, baik produknya ditemukan maupun tidak.

**Sales Proyek**

7. Buka aktivitasnya, lalu baca hasilnya di Inquiry. Bila produknya sudah siap, lanjutkan ke penawaran. Bila tidak, tawarkan pengganti atau beri tahu pelanggan.

## 5. Aturan & Guardrail di Balik Layar

- **Permintaan yang sama digabung.** Bila dua sales meminta barang yang sama, Pembelian melihat satu permintaan dengan dua asal, bukan dua pekerjaan.
- **Menutup tanpa alasan ditolak.** **Catatan Hasil** wajib diisi, supaya pencarian yang gagal tidak diulang dari nol.
- **Kandidat belum tentu bisa ditawarkan.** Spesifikasi, modal, dan harganya masih harus disahkan.

Alur dari kandidat sampai harga jual ada di [barang belum ada di katalog](/help/E2E-L3-02).

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kandidatnya tidak cocok | Kebutuhannya hanya ditulis nama merek | Lengkapi rentang, ketelitian, dan standar sebelum meminta |
| Barangnya ternyata sudah ada | **Cocokkan Produk** dilewati | Pilih produknya di baris, lalu minta Pembelian membatalkan pencarian |
| Tidak ada kabar | Pencariannya belum selesai | Buka Inquiry-nya, lalu lihat status pencariannya |
| Tender hampir tutup | Pencarian belum selesai | Tanyakan perkiraan ke Pembelian. Jangan menawarkan barang yang belum pasti ada |

## 7. Checklist Selesai dengan Benar

- [ ] Kebutuhannya memuat angka, bukan hanya nama barang.
- [ ] Permintaannya punya nomor dan penanggung jawab.
- [ ] Pelanggan sudah mendapat jawaban, termasuk bila barangnya tidak ada.
