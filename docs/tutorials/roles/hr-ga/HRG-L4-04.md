---
id: HRG-L4-04
title: "Survei karyawan tanpa nama yang jujur dijawab"
summary: "Tanyakan sedikit, jaga kerahasiaannya, lalu tunjukkan apa yang berubah karenanya."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L4
category: control_strategy
modules: [clickerp_hcm_insight]
menu_paths:
  - "Karyawan ▸ Wawasan ▸ Survei Karyawan"
deep_links:
  - label: "Buka Survei Karyawan"
    url: "/odoo/action-clickerp_hcm_insight.action_pulse"
    required_permissions: [hr.group_hr_user]
tags: [survei karyawan, kepuasan kerja, anonim, masukan, suasana kerja]
required_permissions: [hr.group_hr_user]
visibility: role_restricted
status: verified
sandbox_anchor: null
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: ["Buka Survei", "Tutup Survei"]
evidence_files:
  - addons/clickerp_hcm_insight/models/pulse.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Pimpinan, yang menindaklanjuti hasilnya |
| **Dipakai saat** | Dua sampai empat kali setahun, atau setelah perubahan besar |
| **Yang harus sudah ada** | Kesediaan pimpinan untuk menindaklanjuti sedikitnya satu hal |
| **Hasil akhir** | Tiga hal terpenting diketahui, dan satu di antaranya diperbaiki |

## 2. Skenario Lapangan

Dalam rapat, semua orang bilang baik-baik saja. Dua bulan kemudian tiga orang mengundurkan diri.

Alasannya sama: beban kerja yang tidak merata. Tidak ada yang berani mengatakannya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Survei Karyawan ▸ Baru**. Baca pertanyaan contohnya, yaitu empat pertanyaan berskala dan satu komentar.
2. **Jangan klik Buka Survei.** Semua karyawan langsung mendapatkannya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Survei Karyawan ▸ Baru**. Pakai pertanyaan contohnya, atau ubah seperlunya. Paling banyak tujuh.
2. Isi tanggal tutupnya, sekitar dua minggu.
3. **Umumkan dulu:** untuk apa surveinya, bahwa jawabannya tanpa nama, dan kapan hasilnya dibagikan.
4. Klik **Buka Survei**. Karyawan mengisinya dari **Kepegawaian Saya**.
5. Ingatkan sekali di tengah waktunya. Jangan menanyakan siapa yang belum mengisi.
6. Setelah ditutup, baca hasilnya bersama pimpinan. Bagikan ke semua orang, termasuk yang kurang enak dibaca.

> **Estafet ke pimpinan:** pilih **satu** hal untuk diperbaiki dalam 30 hari, sebutkan penanggung jawabnya, dan umumkan setelah selesai.

## 5. Aturan & Guardrail di Balik Layar

- **Yang disimpan hanya jawabannya,** tanpa nama, akun, atau waktu.
- **Hasil baru tampil bila penjawabnya sedikitnya lima orang.** Departemen kecil digabung supaya tidak bisa ditebak.
- **Hasilnya baru dihitung setelah surveinya ditutup.**
- **Komentar bisa mengungkap penulisnya dari isinya.** Hanya orang yang ditunjuk yang bisa membacanya, dan jangan mencari tahu siapa penulisnya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Buka Survei** ditolak | Karyawan yang punya akun kurang dari lima | Tunggu sampai cukup, atau bicaralah langsung |
| Yang mengisi sedikit | Tidak percaya surveinya benar-benar tanpa nama | Jelaskan aturannya, dan tunjukkan perubahan dari survei sebelumnya |
| Hasilnya disembunyikan | Penjawabnya terlalu sedikit | Itu melindungi mereka. Ulangi lain kali, jangan diakali |
| Hasilnya buruk untuk satu atasan | Pertanyaan tentang atasan | Bicarakan empat mata, dengan niat membantu |

## 7. Checklist Selesai dengan Benar

- [ ] Hasilnya sudah dibagikan ke semua karyawan.
- [ ] Satu perbaikan sudah diumumkan beserta penanggung jawabnya.
