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
last_verified_at: "2026-12-31"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Catat Lot"]
evidence_files:
  - addons/clickerp_mrp_shopfloor/models/workorder.py
  - addons/clickerp_mrp_shopfloor/models/component.py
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

1. Buka **Shop Floor**, lalu buka kartu pekerjaannya. Di bagian **Komponen** tertulis nomor sensor yang dipesankan.
2. Ambil sensor dengan nomor yang sama dari gudang, dan cocokkan dengan labelnya.
3. Bila nomornya sama, tidak ada yang perlu dicatat. Sensor itu terpakai sendiri saat produksinya ditutup.
4. Bila Anda memakai sensor lain, klik **Catat Lot**, pindai nomor yang benar-benar dipasang, lalu klik **Simpan**. Nomor yang dipesankan dilepas otomatis.
5. Kerjakan perakitannya seperti biasa.
6. Klik **Registrasi Produksi** pada kartunya, lalu tulis satu nomor seri per baris untuk unit jadinya.
7. Tempel label nomor unit sebelum unitnya pindah meja, lalu tutup produksinya.

> **Estafet dari Gudang:** minta sensor sesuai nomor yang dipesankan, bukan sembarang sensor dengan tipe yang sama.

> **Estafet ke Teknisi QC:** serahkan unit yang labelnya sudah terpasang. Hasil ujinya harus menyebut nomor unit itu.

## 5. Aturan & Guardrail di Balik Layar

- **Sistem memesankan satu sensor per unit** begitu stoknya tersedia. Nomor itulah yang dipotong saat produksi ditutup.
- **Catat Lot mengganti, bukan menambah.** Nomor yang Anda catat menggantikan nomor yang dipesankan, dan mencatat nomor yang sama dua kali tidak mengubah jumlahnya.
- **Hanya nomor yang ada di stok yang diterima.** Pengecualiannya dicatat Manajer Produksi dengan alasan, dan alasannya tertulis di order.
- **Kelebihan ditolak.** Bila kebutuhannya sudah lengkap, lepas dulu nomor yang keliru.
- **Setiap nomor yang dicatat atau dilepas tertulis** di catatan order produksinya.
- **Satu nomor seri hanya boleh dipakai sekali.** Sensor yang sudah terpasang di unit lain ditolak.
- **Tanpa nomor unit, sistem membuatkan nomor urut** saat produksi ditutup, dan nomor itu belum tentu sama dengan labelnya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Nomor yang dicatat ternyata keliru | Salah ambil atau salah pindai | Klik **Catat Lot**, klik **Lepas** di samping nomornya, lalu catat yang benar |
| Pesan "hanya perlu … dan sudah tercatat …" | Kebutuhannya sudah lengkap | Lepas nomor yang tidak dipasang. Bila memang memakai lebih banyak, buka **Opsi ▸ Tambah Komponen** |
| Nomor ditolak: "tidak ada di stok" | Salah ketik, atau sensornya belum diterima di gudang | Pilih nomor mirip yang ditawarkan, atau pindai ulang. Bila labelnya memang begitu, minta Gudang mencatat penerimaannya, atau minta Manajer Produksi mencatatnya dengan alasan lewat **Tetap Catat** |
| Nomor ditolak: "ada di" lokasi lain | Sensornya masih tercatat di gudang lain | Minta Gudang memindahkannya dulu, atau pasang sensor lain |
| Nomor ditolak: "sudah dicatat terpasang di" atau "sudah keluar dari stok" | Nomor itu dipakai order lain atau sudah dikirim | Baca labelnya sekali lagi. Bila benar, periksa order yang disebut |
| Pesan "baru pertama kali tercatat" | Stok lama diterima sebelum pelacakan nomor seri menyala | Cocokkan sekali lagi dengan labelnya. Bila keliru, klik **Lepas** |
| Muncul **Peringatan Konsumsi** saat produksi ditutup | Jumlah sensor berbeda dari kebutuhan, misalnya ditambah lewat **Perincian** | Bila memang terpakai, klik **Konfirmasi**. Bila tidak, klik **Buang** dan perbaiki barisnya di **Perincian** |
| Pesan "Nomor seri telah ditetapkan" | Nomor itu sudah tercatat di unit lain | Baca labelnya sekali lagi. Bila benar, periksa unit sebelumnya |
| Kolom nomor seri tidak ada | Pelacakannya belum menyala, atau produknya belum dilacak | Minta Administrator menyalakan **Nomor Seri & Lot**, dan Gudang mengatur produknya |
| Ingin tahu unit mana yang memakai sensor ini | Sensornya diumumkan bermasalah | Ikuti [Lacak alat ini masuk kapan dan dikirim ke siapa lewat nomor serinya](/help/GDG-L3-02) |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap baris sensor berjumlah 1 per unit.
- [ ] Nomor yang tertulis **terpasang** atau **dipesankan** di kartunya sama dengan label sensornya.
- [ ] Nomor unit jadi sama dengan label yang ditempel.
- [ ] Tidak ada nomor asing di daftar nomor seri.
