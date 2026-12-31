# Konvensi Integrasi ClickERP

Aturan yang membuat modul ClickERP bekerja sebagai satu sistem (hasil audit integrasi, gelombang 2–6).

## 1. Prinsip
- Modul inti (Persetujuan, Sign, Dokumen, Planning, Helpdesk, ...) **tidak saling mengimpor**. Penghubung lintas modul tinggal di `clickerp_roles` ("Peran & Integrasi Lintas Modul"), yang boleh bergantung pada semuanya.
- Integrasi memakai **mixin + hook**, bukan menyalin kode.
- Setiap integrasi baru wajib punya tes (di `clickerp_roles/tests`) dan, bila lintas banyak langkah, satu tes end-to-end.

## 2. Mixin dan layanan bersama
| Kebutuhan | Pakai | Catatan |
|---|---|---|
| Menjaga aksi transaksi sampai disetujui | `clickerp.approval.mixin` (`_approval_check()` di awal aksi) + aturan di Persetujuan ▸ Konfigurasi ▸ Gerbang | Nonaktif bawaan (opt-in). Tombol dan status tampil sendiri di formulir; `_approval_applicable()` menentukan sampai kapan tombolnya relevan. Nominal memakai nilai mutlak dalam mata uang perusahaan: field Monetary dikonversi pada `_approval_date()`, dan tanpa kurs selalu perlu persetujuan. Dokumen berisi campuran mata uang menimpa `_approval_parts()`. Hook `_clickerp_on_approval(request, state)` |
| Membuat atau menutup permintaan persetujuan dari kode | `self.env['clickerp.approval.request'].sudo().create({... 'res_model', 'res_id', 'approver_ids'})`, lalu `action_confirm()` | Status, keputusan, dan tautan transaksinya hanya bisa ditulis dengan sudo; begitu juga isi dan penyetujunya setelah dikirim. Periksa hak penggunanya sebelum memakainya. Tidak ada kunci konteks yang membukanya |
| Meminta tanda tangan dari rekaman | `clickerp.sign.mixin` (`action_request_signature()`) | Hook `_clickerp_on_signed(request)`; `_clickerp_sign_partner()` menentukan penandatangan pertama |
| Memasukkan lampiran ke Dokumen | Aturan di `clickerp.documents.central` (Pengaturan ▸ ClickERP ▸ Sentralisasi File) | Sub-folder dari `group_field` |
| Mencari/membuat kontak dari email | `res.partner._clickerp_find_or_create(email, name, **vals)` | Jangan `search/create` partner manual |
| Memanggil model AI | `clickerp.ai.service.complete / ask_text / ask_json(purpose, ...)` | Wajib: log audit, kuota, penyamaran data pribadi. Tes melarang `_get_provider` langsung |
| Mengirim email | `mail.template` + `template.clickerp_send(record, email_to, **ctx)` | Layout bermerek; tes melarang `mail.mail.create` tertulis |
| Tugas dari dokumen | `clickerp.task.mixin` dari `clickerp_project`; dari kode lewat `clickerp.task.service.create_task(record, nama, ...)` | Dipasang di `clickerp_roles/models/task_links.py`, tanpa XML. Isi `_task_end()` supaya tugasnya selesai bersama dokumennya. [Rincian](kelola-kerja/README.md) |
| Dokumen di Pekerjaan Saya | `_work_state()` di `work_hooks.py`, lalu satu baris di `clickerp_roles/models/my_work_documents.py` | Hanya dokumen yang sedang menjadi giliran penggunanya |
| Kabar ke penanggung jawab baru | `pi.owner.mixin` untuk dokumen dengan `owner_id` | Dokumen dengan `user_id` sudah dikabari bawaan |
| Pengukuran kinerja | `clickerp.work.source.mixin` dari `clickerp_performance`: isi `_work_fields`, `_work_codes()`, dan `_work_state()` | Dipasang di `clickerp_roles/models/work_hooks.py`; dokumen baru tidak perlu isian tambahan |
| Rekomendasi per dokumen | `add_subject`, `add_fact`, `add_process`, `add_relations` di `clickerp_roles/models/insight_catalog.py` dan `insight_processes.py` | Setelah terdaftar, dokumennya bisa dipakai di Rule Studio. [Rujukan teknis](insights/TEKNIS.md) |
| Ringkasan rekomendasi | `@rule(code, [model...])` dari `clickerp_insights` | Lihat `clickerp_roles/models/insight_rules.py` |
| Tindakan dari rekomendasi | `@action(kode, inputs=[...])` atau `add_workflow(model, tombol, label, sensitive=...)` | Yang sensitif selalu lewat persetujuan |
| Aksi yang boleh diusulkan AI | `METHOD_WHITELIST` (diperluas di `clickerp_roles/models/bridges.py`) | AI tidak boleh menyetujui/menolak persetujuan |
| Galat atau petunjuk yang menuju layar lain | `guide_error`, `settings_error`, `guide_note`, `guide_toast` dari `clickerp_guide.navigation` | [Cara memakainya](STANDAR_PANDUAN_PENGGUNA.md#5-petunjuk-yang-bisa-diklik); dijaga `scripts/check_actionable_guidance.py` |
| Penjelasan dan konfirmasi tombol | `describe`, `facts`, `asks_when`, `adds` dari `clickerp_guide.action_info`, di `action_info.py` modulnya | [Cara menulisnya](STANDAR_PANDUAN_PENGGUNA.md#8-penjelasan-tindakan); dijaga `scripts/check_action_explanations.py` |
| Peristiwa untuk Otomasi Pemasaran | `marketing.campaign._trigger_event(kind, partner)` + `event_type` via `selection_add` | Bawaan: langganan, keranjang, pembelian, tiket ditutup, janji temu dikonfirmasi, dokumen ditandatangani |

## 3. Izin
Lihat `docs/IZIN_DAN_PERAN.md`. Ringkas: berikan **peran**, bukan grup satu per satu; setiap model ber-`company_id` wajib punya aturan perusahaan.

## 4. Penamaan hook
`_clickerp_on_<peristiwa>(...)` untuk hook yang bisa ditimpa modul lain; metode publik (tanpa awalan `_`) untuk yang dipanggil templat email/UI.

## 5. Pengaturan
Semua pengaturan dapat dijangkau dari **Pengaturan ▸ ClickERP** (pengguna & peran, AI, gerbang persetujuan, dokumen, sentralisasi, planning). Pengaturan baru dipasang sebagai item menu di sana.

## 6. Panduan pengguna (wajib)
Setiap modul/fitur baru wajib mengikuti **`docs/STANDAR_PANDUAN_PENGGUNA.md`**: panduan per status (`data/guide.xml`), bantuan layar kosong, penyorotan tombol, `help=` pada field penting, form sendiri dengan nama rekaman yang bermakna, dan galat yang menyebut langkah perbaikan. Ditegakkan oleh `clickerp_roles/tests/test_guide_standard.py`.

## 6a. Layar khusus harus bisa digulir (wajib)
Akar templat *client action* memakai kelas `o_action`; tema ClickERP membuatnya otomatis bisa digulir ke bawah. Jangan menimpa `overflow` akar menjadi `hidden` kecuali layar itu punya wadah gulir sendiri di dalamnya (mis. Shop Floor, Barcode). Periksa setiap layar baru di jendela pendek (tinggi ±520 px) dan di ukuran HP. Dijaga oleh `clickerp_theme/tests/test_theme.py`.

## 7. Zero-Friction Data Entry (wajib)
Setiap modul/fitur baru mengikuti **`docs/STANDAR_ZERO_FRICTION.md`**: maks 5 field wajib saat draf (sisanya `required_on_stage`), tier tampilan, hierarki derived → preset → lookup → parse → manual, minimal satu jalur cepat (tempel/seret, Duplikat & Ubah, Terapkan Preset, quick-create lewat gatekeeper anti-duplikat), keluaran `{value, source, confidence}` dengan sorotan keyakinan rendah. Pakai `clickerp.smartfill.service` / `clickerp.smartfill.mixin` — jangan membuat mekanisme sendiri. Ditegakkan oleh `clickerp_roles/tests/test_zero_friction_standard.py` (laporan untuk modul lama, gagal-keras untuk yang ditandai).

| Kebutuhan | Pakai |
|---|---|
| Menguraikan teks tempelan/berkas | `env['clickerp.smartfill.service'].parse_text(profil, teks)` + `@smartfill_profile` |
| Penanda tier/tahap/preset | `clickerp.smartfill.mixin` (`_zf_ui_tier`, `_zf_required_on_stage`, `_zf_preset_fields`) |
| Isian per mitra/kategori | `clickerp.smartfill.preset` |
| Membuat master baru cepat | `service.quick_create_partner()` (melewati `partner.dedupe.service`) |

## 8. README dan Riwayat Pembaruan (wajib)
Setiap modul baru atau perubahan yang terasa oleh pengguna dicatat **di commit atau branch yang sama**:

1. **`CHANGELOG.md`**: tambahkan di tanggal dan jam commit-nya (WIB), paling atas di bawah **Baru** atau **Lebih baik**. Hal yang harus dilakukan admin masuk ke **Perhatikan saat memperbarui**, tanpa jam. Tulis manfaatnya dalam satu atau dua kalimat, beserta tautan panduannya.
2. **`README.md`**: tambahkan modul baru ke tabelnya, sesuaikan jumlah modul, dan tambahkan yang paling bermanfaat ke **Pembaruan Terbaru** (paling banyak sepuluh baris) dengan waktu yang sama.
3. Jalankan `python3 tools/periksa_readme.py`.

Contoh tulisannya ada di [Merawat README](MERAWAT_README.md).

Yang dicatat: fitur baru, perubahan cara kerja, keamanan dan privasi, serta hal yang harus dilakukan admin. Yang tidak dicatat: perbaikan kecil, perapian kode, dan perubahan tes. Sebutkan terus terang bila sebuah fitur belum diuji di keadaan nyata.
