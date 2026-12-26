# Templat studi kasus

Salin blok di bawah ke `roles/<peran>/<KODE>.md` atau `end-to-end/<KODE>.md`. Isi kepala harus sama dengan barisnya di [REGISTRY.md](REGISTRY.md); alat validasi menolak bila berbeda.

```markdown
---
id: SLB-L1-01
title: "Judul persis seperti di REGISTRY.md"
summary: "Satu kalimat: masalahnya dan apa yang dicapai pembaca."
primary_role: sales-b2b
related_roles: [purchasing]
department: "Penjualan"
level: L1
category: daily_ops
modules: [clickerp_pi_inquiry]
menu_paths:
  - "Produk Intelijen ▸ Inquiry ▸ Ruang Kerja Inquiry"
deep_links:
  - label: "Buka Ruang Kerja Inquiry"
    url: "/odoo/action-clickerp_pi_inquiry.action_pi_workspace"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [inquiry, permintaan]
required_permissions: [clickerp_pi_core.group_pi_sales]
visibility: role_restricted
status: draft
sandbox_anchor: "Cara menemukan contoh datanya, tanpa nama pelanggan atau orang."
last_verified_at: null
friction_level: moderate
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-XXX-01]
key_buttons: ["Cocokkan Produk"]
evidence_files:
  - addons/clickerp_pi_inquiry/models/quote.py
---

## 1. Kartu Identitas

Siapa yang mengerjakan, kapan dipakai, dan apa yang harus sudah ada.

## 2. Skenario Lapangan

Masalah nyatanya, dan mengapa cara manual rawan bocor atau telat.

## 3. Latihan Langsung di Data Sandbox 2026

Saringan atau ciri data yang bisa langsung dicoba.

## 4. Langkah Penyelesaian & Titik Estafet

1. Langkah berurutan per peran. Nama menu dan tombol ditulis **persis** seperti di layar.

> **Estafet ke Pembelian:** sebutkan apa yang diserahkan dan bagaimana penerimanya tahu.

## 5. Aturan & Guardrail di Balik Layar

Mengapa sistem menahan atau memperingatkan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|

## 7. Checklist Selesai dengan Benar

- [ ] Dua atau tiga tanda yang bisa diperiksa.
```

## Aturan menulis

- Jalankan alurnya dulu di server latihan, baru tulis. Jangan menyebut menu, tombol, atau hasil yang belum dilihat.
- Yang belum bisa dibuktikan ditulis terus terang, atau kasusnya tetap `planned`.
- Tanpa nama perusahaan, orang, atau pelanggan sungguhan, dan tanpa angka dari data perusahaan. Repo ini publik.
- Tidak ada HTML. Tautan hanya ke `/odoo/...` yang terdaftar di `deep_links`, ke `/help/<KODE>`, atau ke tutorial bergambar.
- `sandbox_anchor` boleh `null` bila tidak ada data latihannya.

## Mencari yang ribet

Saat menulis, catat ke `_friction/friction_backlog.json` dan uraikan di `_friction/bagian-8/<KODE>.md`. Keduanya [tidak ikut di repo](README.md#daftar-peluang-disimpan-terpisah), jadi jangan menulis kode `FRIC-...` di isi artikel. Yang dicatat adalah alur yang:

1. butuh 5 langkah manual atau lebih, berulang harian atau mingguan;
2. menyalin atau mengetik ulang data yang sudah ada di sistem;
3. mengandalkan ingatan untuk aturan seperti margin, termin, DP, minimum pesanan, stok, atau piutang;
4. dimulai dari bahan yang tidak rapi, misalnya PDF pesanan atau pesan panjang;
5. membuat orang mengejar persetujuan atau tindak lanjut tanpa pengingat.

Banyak langkah belum tentu ribet. Langkah yang memang berfungsi sebagai kendali, misalnya persetujuan orang kedua, ditulis di `control_steps` dan tidak boleh hilang dari target.

Pilih solusi dari yang paling atas: isian otomatis, pagar otomatis, aturan atau playbook dengan izin bertingkat, lalu AI opsional yang selalu dikonfirmasi orang. `requires_ai: true` wajib menjelaskan mengapa cara tanpa AI tidak cukup.

| Prioritas | Ukurannya |
|---|---|
| P0 | Kendali uang, stok, atau persetujuan bisa dilewati, dan sudah dibuktikan dengan menjalankannya |
| P1 | Risiko salahnya tinggi dan terjadi harian, mingguan, atau bulanan; atau risikonya sedang tetapi terjadi setiap hari |
| P2 | Risiko sedang yang mingguan atau bulanan, atau risiko tinggi yang jarang |
| P3 | Hanya kurang nyaman |

## Setelah sebuah friction diselesaikan

Begitu statusnya menjadi `done_simplified`:

1. periksa hasilnya di layar dan hitung ulang langkahnya;
2. **pendekkan tutorialnya**, hapus jalan memutar yang tidak perlu lagi, dan perbarui `current_step_count`;
3. isi `resolution_evidence`, lalu jalankan `verifikasi <KODE>` dan `build-index`.

Alat validasi menolak friction yang selesai tetapi jumlah langkah tutorialnya masih di atas target.
