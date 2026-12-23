# Standar Panduan Pengguna ClickERP

**Prinsip:** pengguna tidak boleh bingung "sekarang saya harus apa?". Setiap layar harus memberi tahu (1) apa yang sedang terjadi, (2) apa yang harus dilakukan berikutnya, dan (3) di mana tombolnya. Standar ini **wajib** untuk setiap modul baru dan setiap fitur baru, dan ditegakkan oleh tes (`clickerp_roles/tests/test_guide_standard.py`).

## 1. Alat yang tersedia (modul `clickerp_guide`, otomatis ada di semua modul)
| Alat | Fungsi | Dipakai untuk |
|---|---|---|
| **Banner "Langkah Anda"** | Kartu di atas form: judul, penjelasan, langkah bernomor, tombol "Tanya AI". Isinya berubah menurut status rekaman dan hak pengguna. | Alur kerja berstatus (draf → konfirmasi → selesai) |
| **Penyorotan tombol/field** | Tombol atau field yang harus dikerjakan berdenyut (outline ungu); field bisa diberi petunjuk di bawahnya. | Menunjuk "klik yang ini" |
| **Bantuan layar kosong** | Daftar yang masih kosong menampilkan penjelasan dan langkah pertama (otomatis untuk semua aksi ClickERP). | Pengguna baru |
| **Tanya AI** | Dari banner atau menu Tindakan; AI membaca rekaman dan menjelaskan langkah berikutnya. | Kasus yang tak tercakup aturan |
| **`help=` pada field** | Ikon "?" di label field. | Arti dan akibat sebuah isian |
| **Chatter/pesan sistem** | Catatan otomatis atas apa yang terjadi. | Jejak, bukan petunjuk |

Pengguna dapat menyembunyikan banner (tautan "Sembunyikan panduan") dan memunculkannya lagi lewat "Tampilkan panduan".

## 2. Kewajiban per modul baru (daftar periksa)
1. **Panduan per model berstatus.** Setiap model yang punya `state`/`status`/`sub_state`/`stage_id` dan form wajib punya aturan panduan untuk **setiap status** yang menuntut tindakan pengguna (dan satu untuk status akhir). File: `data/guide.xml`, didaftarkan di `__manifest__.py`.
2. **Layar kosong.** Satu aturan `scope="screen"` untuk model utama (judul "Belum ada …" + satu langkah pertama). Aksi ber-`help` buatan sendiri tidak ditimpa.
3. **Penyorotan.** Isi `highlight_buttons` dengan atribut `name` tombol yang harus diklik (dites: tombol harus ada di form). Isi `highlight_fields` untuk isian wajib berikutnya.
4. **Field.** Setiap field yang artinya tidak jelas dari labelnya, atau yang berakibat besar (mis. mode otomatis, batas nominal), punya `help="…"` berbahasa Indonesia: *apa ini* dan *apa akibatnya*.
5. **Form sendiri.** Jangan memakai form otomatis Odoo untuk model yang dilihat pengguna; buat `form` yang mengelompokkan informasi, memberi judul bagian, dan menaruh tombol utama di `<header>` dengan `string` yang jelas. Setiap tombol berisiko memakai `confirm="…"`.
6. **Nama tampilan rekaman.** Atur `_rec_name`/`display_name` supaya judul halaman bermakna (bukan "model,123").
7. **Galat yang membantu.** `UserError`/`ValidationError` menyebut *apa yang salah* dan *apa yang harus dilakukan* ("Isi pemasok dulu, lalu klik Konfirmasi"), bukan istilah teknis.
8. **Dokumentasi.** Daftar uji manual di dokumen modul menyebut teks panduan yang seharusnya muncul.

Model baris/anak yang hanya tampil di dalam form induknya boleh tidak punya aturan sendiri (daftarkan di `LEGACY_UNCOVERED` hanya bila benar-benar anak/sistem; jangan menambahkan model kerja pengguna).

## 3. Cara menulis aturan
```xml
<record id="guide_<modul>_<model>_<status>" model="clickerp.guide.rule">
    <field name="code">guide_<modul>_<model>_<status></field>
    <field name="model_id" search="[('model', '=', 'x.y')]"/>
    <field name="scope">record</field>           <!-- record | new | screen -->
    <field name="domain">[('state', '=', 'draft')]</field>   <!-- boleh memakai uid dan today -->
    <field name="level">action</field>           <!-- action | warning | success | info -->
    <field name="title">Kalimat singkat: apa yang terjadi / harus dilakukan</field>
    <field name="body">Mengapa dan apa akibatnya.</field>
    <field name="steps">Langkah 1 (sebut nama tombol persis seperti di layar)
Langkah 2</field>
    <field name="highlight_buttons">action_confirm</field>
    <field name="highlight_fields">partner_id</field>
    <field name="field_hints">partner_id|Pilih pelanggan</field>
</record>
```
Bila logikanya tak cukup dengan domain: `@register_guide('model')` (fungsi Python) atau metode `_clickerp_guide()` pada model.

### Aturan penulisan
- **Bahasa awam, Bahasa Indonesia.** Hindari istilah teknis (`transaksi`, `domain`, nama field). Tulis seolah menjelaskan kepada staf baru.
- **Judul** ≤ 90 karakter, berupa keadaan atau perintah: "Menunggu keputusan Anda — belum ada yang berubah".
- **Langkah** ≤ 6, kata kerja di awal, **nama tombol dalam tanda kutip persis seperti di layar** ("Klik “Setujui & Jalankan”").
- **Katakan akibatnya**, terutama untuk tindakan yang tidak mudah dibatalkan ("Stok akan berpindah").
- **Level:** `action` = ada yang harus Anda lakukan; `warning` = ada masalah/risiko; `success` = beres, tak perlu tindakan; `info` = konteks.
- **Maksimal 3 panduan** tampil sekaligus (yang `warning`/`action` didahulukan). Jangan menulis panduan untuk hal yang jelas dengan sendirinya.
- Jangan menjanjikan fitur yang belum ada.

## 4. Penegakan (tes)
`clickerp_roles/tests/test_guide_standard.py`:
- model ClickERP berstatus tanpa panduan → **gagal** (kecuali daftar `LEGACY_UNCOVERED`, yang tidak boleh ditambah untuk model kerja);
- tombol yang disorot harus ada di form modelnya;
- judul ≤ 90 karakter, langkah ≤ 6, panduan `action`/`warning` wajib punya langkah atau penjelasan;
- setiap aksi daftar ClickERP harus menghasilkan bantuan layar kosong yang informatif.

## 5. Admin dapat menyesuaikan
Pengaturan ▸ Pengguna & Perusahaan ▸ **Panduan Pengguna**: ubah teks, nonaktifkan, atau batasi per grup tanpa menyentuh kode. Teks bawaan modul diperbarui saat modul diperbarui; untuk teks sendiri, nonaktifkan aturan bawaan dan buat aturan baru.

## 6. Batas yang diketahui
- Panduan mengikuti kondisi yang **tersimpan**; perubahan yang belum disimpan belum memicu panduan baru. Banner diperbarui sendiri setelah tombol formulir, simpan, dan pindah rekaman (tes peramban: `clickerp_guide/static/tests`, buka `/web/tests`).
- Penyorotan memakai atribut `name` tombol; tombol yang memakai ID aksi numerik tidak dapat disorot.
- Banner tampil pada form di halaman utama, bukan pada dialog/wizard (wizard sebaiknya memuat teks penjelasnya di dalam formnya).
- Panduan untuk antarmuka non-form (Gantt, Shop Floor, Spreadsheet, Barcode) harus ditulis di dalam komponennya sendiri.
