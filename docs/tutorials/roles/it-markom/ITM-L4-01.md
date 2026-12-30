---
id: ITM-L4-01
title: "Promo WhatsApp: uji coba, persetujuan orang kedua, lalu kirim"
summary: "Siapkan promo dalam mode Uji Coba, minta orang kedua menyetujuinya, lalu kirim bertahap."
primary_role: it-markom
related_roles: [sales-b2b, manajer-direksi]
department: "Penjualan & Pemasaran"
level: L4
category: control_strategy
modules: [clickerp_wa_marketing, clickerp_marketing_automation]
menu_paths:
  - "Otomasi Pemasaran ▸ Kampanye"
  - "WhatsApp ▸ Persetujuan Promosi"
  - "WhatsApp ▸ Kendali Kirim Otomatis"
deep_links:
  - label: "Buka Kampanye"
    url: "/odoo/action-clickerp_marketing_automation.action_campaign"
    required_permissions: [clickerp_marketing_automation.group_marketing_automation_user]
  - label: "Buka Persetujuan Promosi"
    url: "/odoo/action-clickerp_wa_marketing.action_wa_approval"
    required_permissions: [clickerp_wa_hub.group_wa_manager]
  - label: "Buka Kendali Kirim Otomatis"
    url: "/odoo/action-clickerp_wa_marketing.action_wa_auto_control"
    required_permissions: [clickerp_wa_hub.group_wa_manager]
tags: [promo, whatsapp, kampanye, persetujuan, uji coba]
required_permissions: [clickerp_wa_hub.group_wa_manager]
visibility: admin_only
status: verified
sandbox_anchor: "Belum ada kampanye di data latihan. Muat templat Promosi untuk mencobanya."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 8
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_wa_marketing/models/campaign.py
  - addons/clickerp_wa_marketing/models/templates.py
  - addons/clickerp_wa_marketing/views/campaign_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| IT & Markom | Menyusun kampanye, mengujinya, lalu menjalankannya |
| Pengelola WhatsApp lain | Memeriksa isi dan penerima, lalu menyetujui |
| Sales | Menjawab balasan yang masuk |
| Manajer | Menentukan tujuan promo dan siapa yang tidak boleh dikirimi |

**Dipakai saat** promo akan dikirim ke banyak pelanggan sekaligus. **Hasil akhirnya** promo terkirim ke penerima yang benar, setelah diperiksa orang kedua.

> Alur persetujuan dan penolakannya sudah dicoba di data latihan. Pengiriman ke nomor sungguhan belum pernah dicoba. Kampanye pertama sebaiknya untuk penerima yang sedikit.

## 2. Skenario Lapangan

Promo akhir tahun dikirim ke seluruh kontak, termasuk pemasok dan pelanggan yang sedang mengajukan keluhan. Puluhan orang memblokir nomornya. Besoknya nomor penjualan itu tidak bisa mengirim pesan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Otomasi Pemasaran ▸ Kampanye**, klik **Muat Templat**, lalu pilih **Promosi**.
2. Ubah isi pesannya dan saringan penerimanya. Baca kotak kuning yang menyebut kekurangannya.
3. Biarkan kampanyenya dalam mode **Uji Coba**. Coba nyalakan pengirimannya dan baca daftar syarat yang belum terpenuhi.

## 4. Langkah Penyelesaian & Titik Estafet

1. **IT & Markom:** buka **Otomasi Pemasaran ▸ Kampanye**, klik **Muat Templat**, lalu pilih **Promosi**.
2. **IT & Markom:** persempit penerimanya. Keluarkan pemasok, karyawan, dan pelanggan yang sedang punya keluhan. Cocokkan jumlahnya dengan perkiraan Anda.
3. **IT & Markom:** ganti bagian `[isi]` di templat pesannya. Tulis nama perusahaan, isi promo, masa berlaku, dan cara berhenti menerima pesan.
4. **IT & Markom:** jalankan dalam mode **Uji Coba**. Tidak ada pesan yang keluar. Periksa beberapa peserta dan baca pesan yang akan mereka terima.
5. **Penanggung jawab kampanye:** klik **Aktifkan Kirim WhatsApp**. Bila ada syarat yang kurang, sistem menyebutkannya satu per satu.

> **Estafet ke Pengelola WhatsApp lain:** kampanyenya kini berstatus **Menunggu Persetujuan** dan muncul di **WhatsApp ▸ Persetujuan Promosi**. Sampaikan tujuan, jumlah penerima, dan tanggal kirimnya.

6. **Pengelola WhatsApp lain:** baca isi pesan, saringan penerima, dan nomor pengirimnya. Klik **Setujui Promosi**, atau **Kembalikan ke Uji Coba** bila ada yang salah.
7. **Penanggung jawab kampanye:** klik **Mulai**. Baca perkiraan hari selesainya, karena pengirimannya dibagi per hari.
8. **IT & Markom:** satu jam pertama, pantau **WhatsApp ▸ Kendali Kirim Otomatis** dan balasan yang masuk. Bila ada yang salah, klik **Hentikan**.

> **Estafet ke Sales:** beri tahu isi promonya sebelum terkirim, supaya balasan pelanggan bisa langsung dijawab.

## 5. Aturan & Guardrail di Balik Layar

- **Semua kampanye mulai dari Uji Coba.** Tidak ada pesan keluar sebelum pengirimannya diaktifkan.
- **Hanya penanggung jawab kampanye yang bisa mengaktifkannya.** Bila penanggung jawabnya diganti, kampanye kembali ke **Uji Coba**.
- **Promosi disetujui orang lain.** Pengecualiannya bila pengelola WhatsApp hanya satu orang. Tunjuk pengelola kedua supaya pemeriksaannya nyata.
- **Mengubah isi, penerima, atau pengirim membatalkan persetujuan.** Harus diminta lagi.
- **Ada batas harian** untuk pengiriman lewat WhatsApp Biasa. Sisanya dikirim hari berikutnya.
- **Lima kegagalan beruntun menghentikan kampanye.** Itu tanda nomor atau sambungannya bermasalah.
- **WhatsApp Biasa berisiko diblokir** bila dipakai untuk promosi massal, walau batasnya dipatuhi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pengaktifan ditolak karena sambungan | OmniCRM belum tersambung, atau penanggung jawab belum punya pasangan akunnya | Selesaikan sambungannya dulu |
| Ditolak karena belum punya nomor | Tidak ada nomor dengan izin **Boleh Kirim Massal** | Pengelola WhatsApp memberi izin pada satu nomor khusus promosi, bukan nomor layanan pelanggan |
| Kampanye kembali ke **Uji Coba** | Penanggung jawab atau isinya diganti | Uji lagi dan minta persetujuan lagi |
| Promo sudah terkirim ke orang yang salah | Saringannya terlalu luas | Klik **Hentikan**. Antrean dibatalkan, tetapi pesan yang sudah terkirim tidak bisa ditarik |
| Nomor diblokir | Terlalu banyak penerima yang melapor | Hentikan semua di **Kendali Kirim Otomatis**, lalu kabari pelanggan lewat kanal lain |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah penerima masuk akal dan tidak memuat pemasok atau karyawan.
- [ ] Tidak ada tulisan `[isi]` yang tertinggal di pesannya.
- [ ] Orang yang menyetujui bukan orang yang menyusun.
- [ ] Sales sudah tahu isi promonya sebelum terkirim.
