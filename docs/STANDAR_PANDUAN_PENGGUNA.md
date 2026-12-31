# Standar Panduan Pengguna ClickERP

**Prinsip:** pengguna tidak boleh bingung "sekarang saya harus apa?". Setiap layar harus memberi tahu (1) apa yang sedang terjadi, (2) apa yang harus dilakukan berikutnya, dan (3) di mana tombolnya. Standar ini **wajib** untuk setiap modul baru dan setiap fitur baru, dan ditegakkan oleh tes (`clickerp_roles/tests/test_guide_standard.py`).

## 1. Alat yang tersedia (modul `clickerp_guide`, otomatis ada di semua modul)
| Alat | Fungsi | Dipakai untuk |
|---|---|---|
| **Banner "Langkah Anda"** | Kartu di atas form: judul, penjelasan, langkah bernomor, tombol "Tanya AI". Isinya berubah menurut status rekaman dan hak pembacanya ([rinciannya](#4-panduan-mengikuti-hak-pembacanya)). | Alur kerja berstatus (draf → konfirmasi → selesai) |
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
5. **Form sendiri.** Jangan memakai form otomatis Odoo untuk model yang dilihat pengguna; buat `form` yang mengelompokkan informasi, memberi judul bagian, dan menaruh tombol utama di `<header>` dengan `string` yang jelas. Setiap tombol berisiko memakai `confirm="…"`. Tombol yang hanya boleh ditekan peran tertentu wajib memakai `groups="…"`, bukan hanya ditolak di Python.
6. **Nama tampilan rekaman.** Atur `_rec_name`/`display_name` supaya judul halaman bermakna (bukan "model,123").
7. **Galat yang membantu.** `UserError`/`ValidationError` menyebut *apa yang salah* dan *apa yang harus dilakukan* ("Isi pemasok dulu, lalu klik Konfirmasi"), bukan istilah teknis. Bila dibereskan di layar lain, sertakan tombolnya ([caranya](#5-petunjuk-yang-bisa-diklik)).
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

## 4. Panduan mengikuti hak pembacanya
Tulis satu aturan untuk orang yang mengerjakannya. Mesin panduan menyesuaikannya sendiri bagi pembaca lain, memakai hak yang sama dengan tombol di layar:

| Pembaca | Yang tampil |
|---|---|
| Berhak menekan tombolnya | Panduan utuh: langkah, sorotan tombol, petunjuk isian |
| Boleh mengubah dokumennya, tetapi tombolnya milik peran lain | Langkahnya tetap terbaca, dengan keterangan "(oleh Akuntan)" pada langkah milik peran lain |
| Hanya melihat | Keadaan dokumennya dan "Dikerjakan oleh Akuntan", tanpa langkah dan tanpa sorotan |

Pada daftar yang masih kosong, orang yang tidak berhak menambah data tidak disuruh klik "Baru". Yang tampil penjelasannya dan "Dikelola oleh …".

Isi tambahan yang kadang perlu ditulis:

- `reader_title` dan `reader_body`: judul dan penjelasan bagi yang hanya melihat. **Wajib bila judulnya berupa perintah** ("Isi angka targetnya" → "Target belum diisi"). Bagian judul sesudah tanda "—" dibuang sendiri, kecuali pada `warning`.
- `actor_group_ids`: siapa yang mengerjakannya, bila tombolnya tampil bagi lebih banyak orang. Contohnya tombol Konfirmasi di penawaran, yang juga tampil bagi Akuntan.

Panduan yang domainnya memakai `uid` dianggap khusus untuk orang itu, jadi tombol "Buka …" pun menjadi langkahnya.

## 5. Petunjuk yang bisa diklik
Petunjuk yang menyuruh ke layar lain harus membawa pembacanya ke sana. Pembantunya ada di `clickerp_guide`:

| Tempat | Pakai |
|---|---|
| Galat | `raise guide_error(env, pesan, 'modul.action_x', 'Buka X', konteks, record=self)` |
| Galat yang dibereskan di Pengaturan | `raise settings_error(env, pesan, 'stock', 'consign_out', 'Buka Titip Jual')`. Bagiannya tersorot |
| Banner atau penjelasan di formulir | Tulis jalurnya, lalu tambahkan `<widget name="clickerp_guide_links"/>` di dalam elemen yang sama |
| Komponen OWL | `<GuideLinks/>` dari `@clickerp_guide/navigation` |
| Pesan dan aktivitas | `guide_note(env, teks, 'modul.action_x', 'Buka X', penerima)` |
| Pemberitahuan singkat | `guide_toast(env, teks, 'modul.action_x', 'Buka X')` |
| Banner "Langkah Anda" dan layar kosong | Cukup tulis jalurnya; tombolnya muncul sendiri |

```python
from odoo.addons.clickerp_guide.navigation import guide_error

raise guide_error(self.env, self.env._('Akun titipan belum dipilih. Isi di Keuangan & Akuntansi ▸ Uang Masuk & Pengembalian ▸ Pengaturan.'),
                  'clickerp_money_control.action_setup_open', self.env._('Buka Pengaturan'), record=self)
```

- **Tulis jalurnya lengkap dengan ` ▸ `**, persis seperti di menu. Judul kelompok di menu turun boleh dilewati.
- **Haknya diperiksa sungguhan:** hak atas modelnya, aturan rekamannya, grup aksinya, dan menunya. `operation` menyebut hak yang diperlukan untuk membereskannya; bawaannya `write`.
- **Yang tidak berhak** tidak mendapat tombol. Ia membaca sebabnya, peran yang mengerjakannya, dan tombol **Minta Bantuan** bila `record` diisi. Permintaannya menjadi satu aktivitas di dokumen itu.
- **Bawa konteksnya:** `res_id` untuk membuka satu dokumen, `search_default_…` untuk menyaring, `default_…` untuk mengisi yang baru.
- **Kelas galatnya tetap** `UserError`, `ValidationError`, atau `AccessError`. Jangan memakai `RedirectWarning` langsung: di versi 20 ia bukan turunan `UserError`, jadi impor dan pekerjaan terjadwal tidak menangkapnya.
- **Tujuannya hanya ID XML aksi.** Alamat website dan aksi yang tidak terdaftar ditolak.
- Belum ada layarnya? Jangan membuat tombolnya. Catat di `scripts/actionable_guidance_allowlist.json` beserta alasannya.

Periksa sebelum commit:

```bash
python3 scripts/check_actionable_guidance.py
```

Skripnya menyebut berkas dan barisnya bila ada galat yang masih menyuruh mencari sendiri, jalur menu yang tidak ada, atau aksi yang tidak terdaftar. Menu baru? Perbarui dulu daftar tujuannya dengan `scripts/navigation_targets.py`.

## 6. Penegakan (tes)
`clickerp_roles/tests/test_guide_standard.py`:
- model ClickERP berstatus tanpa panduan → **gagal** (kecuali daftar `LEGACY_UNCOVERED`, yang tidak boleh ditambah untuk model kerja);
- tombol yang disorot harus ada di form modelnya;
- judul ≤ 90 karakter, langkah ≤ 6, panduan `action`/`warning` wajib punya langkah atau penjelasan;
- setiap aksi daftar ClickERP harus menghasilkan bantuan layar kosong yang informatif;
- setiap panduan diperiksa untuk **setiap peran**: tidak ada yang menyuruh menekan tombol yang tidak tampil baginya, tidak ada judul perintah bagi yang hanya melihat, dan tidak ada "klik Baru" bagi yang tidak berhak menambah data.

## 7. Admin dapat menyesuaikan
Pengaturan ▸ Pengguna & Perusahaan ▸ **Panduan Pengguna**: ubah teks, nonaktifkan, atau batasi per grup tanpa menyentuh kode. Teks bawaan modul diperbarui saat modul diperbarui; untuk teks sendiri, nonaktifkan aturan bawaan dan buat aturan baru.

## 8. Batas yang diketahui
- Tooltip bantuan isian tidak bisa memuat tombol. Tulis kalimat bertombol di bawah isiannya bila tujuannya penting.
- Jalur yang cocok dengan lebih dari satu layar tidak diberi tombol, supaya tidak salah tujuan.
- Panduan mengikuti kondisi yang **tersimpan**; perubahan yang belum disimpan belum memicu panduan baru. Banner diperbarui sendiri setelah tombol formulir, simpan, dan pindah rekaman (tes peramban: `clickerp_guide/static/tests`, buka `/web/tests`).
- Penyorotan memakai atribut `name` tombol; tombol yang memakai ID aksi numerik tidak dapat disorot.
- Banner tampil pada form di halaman utama, bukan pada dialog/wizard (wizard sebaiknya memuat teks penjelasnya di dalam formnya).
- Panduan untuk antarmuka non-form (Gantt, Shop Floor, Spreadsheet, Barcode) harus ditulis di dalam komponennya sendiri.

## 8. Penjelasan tindakan

Tombol yang mengubah data menjelaskan akibatnya sebelum ditekan. Penjelasannya ditulis sekali di `action_info.py` milik modulnya, lalu tampil sendiri sebagai tooltip dan, bila perlu, dialog konfirmasi. Jangan menulis `confirm="…"` di XML.

```python
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('clickerp.rental', 'action_confirm', 'high', 'Mengonfirmasi sewa dan menahan alatnya untuk tanggal itu.',
         effects=['Alatnya tidak bisa disewakan ke pelanggan lain pada tanggal yang sama.'],
         undo='Klik “Batalkan” selama alatnya belum diserahkan.', confirm='Ya, Konfirmasi Sewa')


@facts('clickerp.rental', 'action_confirm')
def _(rentals):
    return [rentals.env._('%s alat ditahan.', len(rentals.line_ids))]
```

| Risiko | Kapan | Yang tampil |
|---|---|---|
| `low` | Membuka, mencari, atau menyiapkan | Tooltip bila namanya kurang jelas |
| `medium` | Mengubah data, tetapi mudah dikoreksi | Tooltip berisi tujuan dan cara mengoreksi |
| `high` | Berdampak ke stok, uang, pesan keluar, atau orang lain | Dialog konfirmasi |
| `critical` | Tidak bisa dibatalkan | Dialog dengan fokus di “Batal”; banyak data harus dicentang dulu, dan tidak bisa dimatikan |

- **Baca kodenya dulu.** Jangan menyebut jurnal, stok, atau email bila metodenya tidak melakukannya. Tulis `undo` hanya bila tombolnya memang ada.
- **Fakta dihitung saat tombolnya diklik**, dengan hak pengguna itu, dan hanya membaca. Bila gagal dihitung, dialognya tetap tampil tanpa fakta.
- **Label tombolnya menyebut tindakannya**, misalnya “Ya, Batalkan Pesanan”. “OK”, “Ya”, dan “Lanjutkan” ditolak.
- **Hanya kadang berbahaya?** Tambahkan `@asks_when(model, metode)`, supaya dialognya hanya muncul pada keadaan itu.
- **Sudah membuka jendela isian?** Isi `opens='…'` sebagai ganti `confirm`, supaya tidak bertanya dua kali.
- **Modul lain menambah akibat?** Pakai `adds(model, metode, 'Kalimatnya.')` di modul itu. Kalimatnya hanya tampil bila modulnya terpasang.
- **Tombol di komponen OWL:** `askAction(this, {model, name, ids, label}, jalankan)` dari `@clickerp_guide/action_confirm`. Jangan memakai `window.confirm`.
- **Dialog bukan pengaman.** Hak akses dan syaratnya tetap diperiksa di metodenya.
- Menurunkan risiko lebih baik daripada menambah pertanyaan. Tanyakan hanya bila salah klik memang merugikan.

Periksa sebelum commit, lalu perbarui [auditnya](ux/CONTEXTUAL_ACTION_INTELLIGENCE_AUDIT.md):

```bash
python3 scripts/check_action_explanations.py --audit
```

Skripnya gagal bila ada tombol yang mengubah data tanpa penjelasan, konfirmasi yang ditulis di XML, atau tombol ikon tanpa nama. Tombol yang namanya sudah cukup didaftarkan di `scripts/action_explanations_allowlist.json`.
