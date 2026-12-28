# Pusat Panduan & Studi Kasus

Studi kasus kerja per peran, dari yang rutin sampai yang jarang terjadi, beserta daftar bagian ClickERP yang masih ribet. Isinya ditulis di folder ini dan dibaca pengguna di aplikasi lewat `/help` atau tombol `?` di bilah atas. Semuanya berjalan tanpa AI.

Isinya juga terbit di situs tutorial, bagian **Panduan kerja sehari-hari**, kecuali kasus khusus administrator dan manajemen. Tutorial bergambar untuk belajar dari nol tetap ada di [situs tutorial](../../tutorial/README.md). Folder ini menjawab pertanyaan lain: "saya sedang menghadapi masalah ini, apa yang harus saya lakukan?"

| Berkas | Isinya | Diubah oleh |
|---|---|---|
| [REGISTRY.md](REGISTRY.md) | Semua kasus, satu baris per kasus | orang |
| [_TEMPLATE.md](_TEMPLATE.md) | Bentuk artikel dan aturan menulis | orang |
| `roles/<peran>/`, `end-to-end/` | Artikel lengkap | orang |
| [gambar.json](gambar.json) | Tangkapan layar per kasus, diambil dari situs tutorial | orang |
| `_friction/` | Daftar bagian yang masih ribet. [Tidak ikut di repo](#daftar-peluang-disimpan-terpisah) | orang |
| [_audit/ACTUAL_MENU_MAP.md](_audit/ACTUAL_MENU_MAP.md) | Semua menu, alamat, izin, dan gap | alat |
| [_audit/catatan_audit.json](_audit/catatan_audit.json) | Catatan menu yang fungsinya belum lengkap | orang |
| `_schemas/` | Bentuk data dan daftar peran | orang |
| `_index/tutorials_index.json` | Indeks | alat |
| `_index/verifikasi.json` | Keadaan layar saat tutorial terakhir diperiksa | alat |

## Perintah

Tidak perlu memasang apa pun selain Python 3.

```bash
python3 tools/tutorials_tool.py validate
```

```bash
python3 tools/tutorials_tool.py build-index
```

`build-index` memvalidasi dulu, lalu menulis indeks dan mengemas isinya ke `addons/clickerp_help/content/`, karena server hanya memasang folder `addons`. `validate` gagal bila kemasannya tertinggal dari sumbernya. Hasilnya selalu sama untuk isi yang sama.

| Perintah lain | Gunanya |
|---|---|
| `tinjau` | Menyebut tutorial yang layarnya berubah sejak terakhir diperiksa. Tambahkan `--ketat` supaya keluar dengan galat |
| `verifikasi <KODE>` | Mencatat bahwa tutorial sudah diperiksa ulang di layar |
| `rekap` | Jumlah kasus per peran, level, dan status |
| `python3 -m unittest discover -s tools/tests` | Tes alat ini |

## Tiga status yang terpisah

| Status | Nilai | Ditulis di |
|---|---|---|
| Tutorial | `planned`, `draft`, `verified`, `deprecated` | REGISTRY dan kepala artikel |
| Fitur | `active`, `partial`, `stub`, `disabled`, `missing` | REGISTRY dan peta menu |
| Friction | `open`, `planned_in_roadmap`, `in_progress`, `done_simplified`, `wont_fix` | friction_backlog.json |

`gap_waiting_feature` tidak ditulis tangan. Nilai itu dihitung saat indeks dibuat: tutorialnya belum ada **dan** fiturnya `missing`, `stub`, atau `disabled`. Dengan begitu keadaan fitur dan keadaan tulisan tidak tercampur.

| Tampil di aplikasi | Artinya |
|---|---|
| Siap Dibaca | Artikelnya `draft` atau `verified` |
| Direncanakan | Fiturnya sudah ada, artikelnya belum |
| Menunggu Fitur | Fiturnya belum ada. Halamannya menjelaskan masalahnya, tanpa tautan ke layar |

## Siapa melihat apa

Semua penyaringan dilakukan di server; yang tidak berhak tidak menerima datanya.

| Akses kasus | Yang bisa membaca |
|---|---|
| `all_internal` | semua karyawan |
| `role_restricted` | pemegang salah satu izin kasus itu, dan manajer panduan. Selama artikelnya belum ditulis: pemegang peran utama dan peran terkaitnya |
| `management_only` | manajer panduan |
| `admin_only` | administrator |

Bagian Peluang Penyederhanaan di tiap kasus, daftar friction, dan usulan pengguna hanya dikirim ke grup **Manajer Panduan** (`clickerp_help.group_help_manager`). Paket peran manajer, direktur, dan administrator sudah memuatnya. Pengguna lain mendapat jawaban `403`.

> [!NOTE]
> Pembatasan itu berlaku di aplikasi. Berkas yang ikut di repo tetap terbaca siapa pun yang bisa membukanya, termasuk kasus khusus manajer dan administrator.

## Daftar peluang disimpan terpisah

Daftar bagian yang masih ribet menyebut kendali yang belum lengkap, jadi `_friction/` dan kemasannya di `addons/clickerp_help/content/` diabaikan oleh `.gitignore`. Semua perintah dan aplikasinya tetap jalan tanpa berkas itu; tab **PR Otomasi & Friction** menjelaskan bahwa daftarnya belum dipasang.

| Berkas di `_friction/` | Isinya | Diubah oleh |
|---|---|---|
| `friction_backlog.json` | Semua temuan beserta buktinya | orang |
| `bagian-8/<KODE>.md` | Uraian untuk satu kasus, tampil di bawah kasusnya | orang |
| `FRICTION_BACKLOG.md` | Tabel yang sama, mudah dibaca | alat |

Untuk memakainya di komputer atau server lain, salin folder `_friction/` ke tempat yang sama, lalu jalankan `build-index`.

> [!WARNING]
> Git tidak menyimpan folder ini, dan menghapus worktree ikut menghapusnya. Simpan salinannya di luar repo setiap kali berubah.

## Mengaudit ulang menu

Lakukan setelah menambah modul, mengganti nama menu, atau mengubah izin. Gunakan server latihan yang memuat semua modul, bukan server kerja. Skripnya membuat pengguna contoh, membaca menunya, lalu membatalkan semuanya.

1. Jalankan `tools/tutorials_audit.py` di dalam shell server dan simpan keluarannya, misalnya `mentah.json`. Perintah lengkapnya ada di kepala skrip.
2. `python3 tools/tutorials_tool.py peta mentah.json`
3. `python3 tools/tutorials_tool.py tinjau`, lalu periksa ulang tutorial yang disebut.
4. `python3 tools/tutorials_tool.py build-index`

Tutorial yang layar, izin, tombol, atau berkas buktinya berubah otomatis tampil dengan tanda **Perlu ditinjau ulang** sampai seseorang memeriksanya dan menjalankan `verifikasi`.

## Dipakai dari modul lain

| Yang dibutuhkan | Cara |
|---|---|
| Kasus untuk satu layar | `getTutorialsForRoute({route, actionId, model})` di `@clickerp_help/library`, atau `GET /clickerp_help/route` |
| Daftar belajar karyawan baru | `getOnboardingChecklist(peran)`, atau `GET /clickerp_help/onboarding?role=<peran>` |
| Membuka satu kasus | tautkan ke `/help/<KODE>` |

Hak selalu dihitung dari pengguna yang masuk; tidak ada parameter izin yang diterima dari peramban.
