---
id: PRD-L2-01
title: "Catat nomor seri sensor dan unit jadi saat merakit"
summary: "Pastikan nomor seri sensor yang terpasang sama dengan yang tercatat, supaya unit yang memakai sensor bermasalah bisa ditemukan."
primary_role: produksi
related_roles: [teknisi-qc, gudang]
department: "Teknik & Layanan"
level: L2
category: variation
modules: [clickerp_mrp_shopfloor, stock]
menu_paths:
  - "Manufaktur ▸ Operasi ▸ Shop Floor"
  - "Manufaktur ▸ Operasi ▸ Order Produksi"
deep_links:
  - label: "Buka Shop Floor"
    url: "/odoo/action-clickerp_mrp_shopfloor.action_clickerp_shopfloor"
    required_permissions: [mrp.group_mrp_user]
  - label: "Buka Order Produksi"
    url: "/odoo/manufacturing"
    required_permissions: [clickerp_roles.group_business_view, mrp.group_mrp_manager, mrp.group_mrp_user]
tags: [nomor seri, sensor, rakit, telusur, shop floor, komponen]
required_permissions: [mrp.group_mrp_user, clickerp_quality.group_quality_user, stock.group_stock_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Manufaktur ▸ Operasi ▸ Order Produksi. Buka satu order yang sudah selesai dan baca tab Komponen. Sensor di data latihan belum dilacak per nomor seri."
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-SHF-01, FRIC-SHF-04]
key_buttons: ["Catat Lot"]
evidence_files:
  - addons/clickerp_mrp_shopfloor/models/workorder.py
  - addons/clickerp_mrp_shopfloor/static/src/shopfloor.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Supervisor Produksi |
| **Dibantu oleh** | Gudang (menyerahkan sensornya) dan Teknisi QC (menguji unitnya) |
| **Dipakai saat** | Merakit panel atau unit yang sensornya punya nomor seri |
| **Yang harus sudah ada** | Pelacakan nomor seri menyala, dan sensor serta unit jadinya dilacak per nomor seri |
| **Hasil akhir** | Setiap unit jadi tercatat memakai sensor nomor berapa |

## 2. Skenario Lapangan

Pabrik sensor mengumumkan satu nomor seri bermasalah. Sensor itu terpasang di salah satu dari dua belas panel yang sudah terkirim.

Bila nomornya tercatat benar, Anda menghubungi satu pelanggan. Bila tidak, Anda harus membongkar dua belas panel di dua belas kota.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Manufaktur ▸ Operasi ▸ Order Produksi**, lalu buka satu order yang sudah selesai.
2. Baca tab **Komponen**. Itulah tempat nomor sensor tercatat bila pelacakannya menyala.
3. Buka **Shop Floor** dan lihat kartunya. Jangan mengklik **Catat Lot** saat berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka order produksinya, lalu klik **Perincian** pada baris sensor. Baca nomor seri yang sudah dipesankan sistem.
2. Ambil sensor dengan nomor yang sama dari gudang, dan cocokkan dengan labelnya.
3. Bila nomornya sama, tidak ada yang perlu dicatat. Sensor itu terpakai sendiri saat produksinya ditutup.
4. Bila Anda memakai sensor lain, buka **Perincian** lagi, ganti barisnya dengan nomor yang benar, lalu klik **Simpan**. Jumlahnya harus tetap 1.
5. Buka **Shop Floor** dan kerjakan perakitannya seperti biasa.
6. Klik **Registrasi Produksi** pada kartunya, lalu tulis satu nomor seri per baris untuk unit jadinya.
7. Tempel label nomor unit sebelum unitnya pindah meja, lalu tutup produksinya.

> **Estafet dari Gudang:** minta sensor sesuai nomor yang dipesankan, bukan sembarang sensor dengan tipe yang sama.

> **Estafet ke Teknisi QC:** serahkan unit yang labelnya sudah terpasang. Hasil ujinya harus menyebut nomor unit itu.

## 5. Aturan & Guardrail di Balik Layar

- **Sistem memesankan satu sensor per unit** begitu stoknya tersedia. Nomor itulah yang dipotong saat produksi ditutup.
- **Catat Lot menambah, bukan mengganti.** Gunakan hanya bila sensornya belum punya nomor yang dipesankan.
- **Satu nomor seri hanya boleh dipakai sekali.** Sensor yang sudah terpasang di unit lain ditolak.
- **Tanpa nomor unit, sistem membuatkan nomor urut** saat produksi ditutup, dan nomor itu belum tentu sama dengan labelnya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Dua sensor tercatat untuk satu unit | **Catat Lot** dipakai padahal sudah ada nomor yang dipesankan | Sebelum produksi ditutup, buka **Perincian** dan hapus baris yang tidak terpasang |
| Pesan "Nomor seri telah ditetapkan" dan jumlahnya 2 | Nomor yang sudah dipesankan dicatat sekali lagi | Kembalikan jumlahnya ke 1 di **Perincian** |
| Nomor yang tidak dikenal muncul | Salah ketik di **Catat Lot**. Nomor baru dibuat tanpa peringatan | Hapus barisnya, lalu pilih nomor yang benar di **Perincian** |
| Pesan yang sama, tetapi jumlahnya 1 | Nomor itu sudah tercatat di unit lain | Baca labelnya sekali lagi. Bila benar, periksa unit sebelumnya |
| Kolom nomor seri tidak ada | Pelacakannya belum menyala, atau produknya belum dilacak | Minta Administrator menyalakan **Nomor Seri & Lot**, dan Gudang mengatur produknya |
| Ingin tahu unit mana yang memakai sensor ini | Sensornya diumumkan bermasalah | Ikuti [Lacak alat ini masuk kapan dan dikirim ke siapa lewat nomor serinya](/help/GDG-L3-02) |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap baris sensor berjumlah 1 per unit.
- [ ] Nomor di **Perincian** sama dengan label sensornya.
- [ ] Nomor unit jadi sama dengan label yang ditempel.
- [ ] Tidak ada nomor asing di daftar nomor seri.
