---
id: ADS-L1-04
title: "PO pelanggan datang: cocokkan dengan penawaran sebelum dikonfirmasi"
summary: "Baca PO pelanggan, lihat bedanya dengan penawaran, lalu putuskan: sesuai, direvisi, atau diterima dengan alasan."
primary_role: admin-sales-cs
related_roles: [sales-b2b]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_po_match, sale]
menu_paths:
  - "Penjualan ▸ Order ▸ Penawaran"
deep_links:
  - label: "Buka Penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
tags: [po pelanggan, cocokkan po, beda harga, beda jumlah, nomor po, lampiran po]
required_permissions: [sales_team.group_sale_salesman, clickerp_roles.group_business_view]
visibility: role_restricted
status: verified
sandbox_anchor: "Penawaran berstatus Penawaran Terkirim. Isi PO-nya boleh ditempel dari contoh di bagian 3."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Cocokkan PO"]
evidence_files:
  - addons/clickerp_po_match/models/po_match.py
  - addons/clickerp_po_match/views/po_match_views.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Admin Penjualan atau sales pemilik penawarannya |
| **Dipakai saat** | Pelanggan mengirim PO atas penawaran yang sudah dikirim |
| **Yang harus sudah ada** | Penawaran berstatus **Penawaran Terkirim**, dan berkas atau isi PO-nya |
| **Hasil akhir** | Nomor PO tercatat, dan setiap perbedaan sudah diputuskan |

## 2. Skenario Lapangan

Penawarannya dua unit. PO yang datang tiga unit, dengan harga yang sama.

Admin hanya melihat nama barangnya lalu mengonfirmasi. Gudang mengirim dua, pelanggan menagih yang ketiga, dan semua orang membuka email lama untuk mencari siapa yang keliru.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu penawaran berstatus **Penawaran Terkirim**, lalu klik **Cocokkan PO**.
2. Di kotak tempel, tulis nomor PO karangan, lalu satu baris judul **Barang**, **Jumlah**, **Satuan**, dan **Harga**. Di bawahnya, tulis barang dari penawaran itu dengan jumlah yang sengaja dilebihkan satu.
3. Klik **Baca PO**, lalu lihat tabel **Perbedaan**.

Berhenti sampai di situ. Tombol **Revisi** dan **Terima Perbedaan** langsung tercatat di penawarannya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka penawarannya, lalu klik **Cocokkan PO**.
2. Lampirkan **Berkas PO**, atau tempel isinya, lalu klik **Baca PO**. PO hasil pindai tidak terbaca: klik **Ketik Sendiri**.
3. Periksa **Nomor PO** dan kolom **Baris Penawaran**. Pilih sendiri barang yang belum dikenali.
4. **Tidak ada perbedaan:** klik **Simpan, PO Sesuai**.
5. **Ada perbedaan dan pelanggan memang mau begitu:** klik **Revisi, Isi dari PO**. Jumlah dan harganya terisi dari PO, dan yang tidak jelas disebutkan. Periksa **Lihat Perubahan**, lalu kirim ulang.
6. **Perbedaannya tidak mengubah kesepakatan:** isi **Alasan Diterima**, lalu klik **Terima Perbedaan**. Contohnya, nama barang di PO ditulis dengan istilah pelanggan.

> **Estafet ke Sales:** bila harganya yang berbeda, tanyakan dulu ke sales pemiliknya sebelum memilih revisi atau diterima.

## 5. Aturan & Guardrail di Balik Layar

- **Pembandingnya penawaran yang terakhir dikirim.** Draf revisi yang belum terkirim tidak dipakai.
- **Batas harga tetap berlaku.** Harga dari PO yang terlalu rendah, atau jumlah di bawah minimum, tetap ditahan saat revisinya dikirim. Ajukan diskon atau persetujuannya seperti biasa.
- **Yang tidak jelas tidak ditebak.** Angka yang tidak terbaca, satuan yang tidak sejenis, dan harga yang sudah termasuk pajak dibiarkan, lalu disebutkan.
- **Terima Perbedaan tidak mengubah isi penawaran.** Yang dikirim dan ditagih tetap angka di penawaran.
- **Alasan wajib diisi** saat perbedaan diterima, dan tersimpan bersama nama pemutusnya.
- **Hasil yang sudah disimpan tidak bisa diubah.** PO pengganti dicocokkan sebagai yang baru.
- **Satuan sejenis disamakan dulu.** Dua lusin dianggap sama dengan 24 unit.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol **Cocokkan PO** tidak ada | Penawarannya masih draf | Kirim dulu penawarannya |
| Semua harga terbaca berbeda | PO menulis harga sudah termasuk PPN | Hitung harga sebelum PPN, lalu betulkan kolom harganya |
| Sebagian baris tidak terisi dari PO | Angkanya tidak jelas, atau barangnya tidak berpasangan | Baca sebabnya di pemberitahuan atau riwayat penawaran, lalu isi sendiri |
| Diskon lama di barisnya hilang | Harga dari PO ditulis sebagai harga bersih | Memang begitu, supaya sama persis dengan PO |
| Barang di PO tidak pernah ditawarkan | Pelanggan menambah barang | Klik **Revisi, Isi dari PO**, lalu tambahkan barangnya sendiri |
| PO yang sama datang lagi | Dikirim lewat email dan chat | Ikuti [PO pelanggan yang sama masuk dua kali](/help/ADS-L3-01) |

## 7. Checklist Selesai dengan Benar

- [ ] Nomor PO tampil di penawarannya.
- [ ] Tombol **PO Pelanggan** di atas penawaran menunjukkan hasilnya.
- [ ] Bila direvisi, pelanggan sudah menerima versi barunya.
