---
id: HRG-L4-02
title: "Aturan SDM yang mengikuti kebiasaan tiap perusahaan"
summary: "Hak melihat data, pemeriksa rekening, pengingat, dan aturan keluar diatur di satu tempat, dengan panduan langkah demi langkah."
primary_role: hr-ga
related_roles: [manajer-direksi, it-markom]
department: "SDM"
level: L4
category: control_strategy
modules: [clickerp_hcm, clickerp_hcm_time]
menu_paths:
  - "Karyawan ▸ Konfigurasi ▸ Panduan Pengaturan"
  - "Karyawan ▸ Konfigurasi ▸ Kebijakan SDM"
deep_links:
  - label: "Buka Kebijakan SDM"
    url: "/odoo/action-clickerp_hcm.action_policy"
    required_permissions: [hr.group_hr_manager]
tags: [kebijakan, pengaturan, hak akses, aturan perusahaan]
required_permissions: [hr.group_hr_manager]
visibility: role_restricted
status: verified
sandbox_anchor: "Kebijakan perusahaan aktif di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 4
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_hcm/models/policy.py
  - addons/clickerp_hcm/views/policy_views.xml
  - addons/clickerp_hcm_time/views/policy_views.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer SDM |
| **Dibantu oleh** | Direksi, untuk memutuskan siapa boleh melihat dan menyetujui apa |
| **Dipakai saat** | Baru mulai memakai menu SDM, atau aturannya berubah |
| **Yang harus sudah ada** | Tidak ada. Isinya sudah terisi aturan yang umum |
| **Hasil akhir** | Setiap perusahaan memakai aturannya sendiri |

## 2. Skenario Lapangan

Satu grup punya dua perusahaan. Yang satu mewajibkan alasan setiap kali KTP dibuka; yang lain tidak. Yang satu mengingatkan kontrak 90 hari sebelumnya; yang lain cukup 30 hari.

Bila aturannya tertanam di program, salah satunya selalu terpaksa menyesuaikan diri.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Karyawan ▸ Konfigurasi ▸ Panduan Pengaturan**.
2. Baca pertanyaan di langkah pertama, lalu tutup lewat **Lanjutkan Nanti**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Karyawan ▸ Konfigurasi ▸ Panduan Pengaturan**.
2. Jawab satu topik tiap langkah, lalu klik **Lanjut**. Topik yang sudah cocok cukup dilewati.
3. Baca **Ringkasan** di langkah terakhir. Klik **Kembali** untuk membetulkan, atau **Selesai** bila sudah sesuai.
4. Untuk mengubah satu hal di kemudian hari, buka **Karyawan ▸ Konfigurasi ▸ Kebijakan SDM** dan tab yang sesuai.

> **Estafet ke Staf SDM:** beri tahu siapa yang kini memeriksa perubahan rekening dan siapa yang boleh membuka data pribadi.

## 5. Aturan & Guardrail di Balik Layar

- **Satu perusahaan satu kebijakan.** Bila bekerja di beberapa perusahaan, pilih perusahaannya dulu di kanan atas.
- **Aturannya sudah berlaku sebelum ditinjau.** Panduan hanya membantu menyesuaikan.
- **Data pribadi selalu tersamar.** Yang diatur adalah siapa yang boleh membukanya, bukan apakah pembukaannya dicatat.
- **Perubahan kebijakan tercatat** di riwayat bawah halamannya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Menunya tidak tampil | Anda bukan Manajer SDM | Minta Administrator memeriksa peran Anda |
| Perubahan rekening tidak bisa diajukan | Pemeriksanya hanya satu orang, dan ia pengajunya | Tambahkan pemeriksa kedua di tab **Rekening** |
| Aturan perusahaan lain yang berubah | Perusahaan aktifnya keliru | Pilih perusahaan yang benar, lalu ulangi |

## 7. Checklist Selesai dengan Benar

- [ ] Tulisan "belum ditinjau" sudah tidak tampil di Kebijakan SDM.
- [ ] Paling sedikit dua orang bisa memeriksa perubahan rekening.
- [ ] Yang boleh membuka data pribadi memang memerlukannya.
