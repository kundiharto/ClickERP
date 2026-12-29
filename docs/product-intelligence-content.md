# Product Intelligence Fase 6 — Konten & Kehadiran Digital (`clickerp_pi_content`)

Konten tentang produk ditulis, ditinjau, dan dicatat terbit di website perusahaan; setiap produk menampilkan di website mana ia tampil beserta URL-nya; sumber yang berubah menandai konten **Perlu Diperbarui**. Tahap awal: **URL dicatat manual**, tautannya diperiksa otomatis. Belum ada konektor CMS atau Search Console.

## 1. Menu (di bawah Produk Intelijen)
- **Konten:** Kalender Konten · Konten · Ide Konten · Antrean Publikasi
- **Kehadiran Digital:** Peta Kehadiran · Website · Halaman Produk per Website · Tempel Daftar URL · Publikasi · Riwayat Alamat · Pemeriksa Tautan

## 2. Alur
1. **Manajer Konten** mendaftarkan website (nama + alamat dasar).
2. **Tim Konten** membuat ide (tombol Baru, atau *Ide Konten* dari aplikasi, FAQ yang ditinjau, relasi produk, dan artikel pengetahuan).
3. *Mulai Menulis* → kerangka dari spesifikasi **terverifikasi** → *Ajukan* → Manajer Konten (bukan penulis/pengaju) menyetujui. Versi yang disetujui tidak dapat diubah.
4. *Jadwalkan* → *Salin Paket Terbit* (judul, isi, dan data SEO versi yang disetujui) → tempel dan tayangkan di website → cocokkan URL yang diusulkan → *Catat Terbit*. Halamannya dibuka sekali untuk mencocokkan judul; bila gagal, muncul peringatan yang bisa dilewati dan ikut tercatat.
5. Bila spesifikasi, harga, aset, atau status produk berubah → konten **Perlu Diperbarui**, halaman tayang **Usang** (atau **Diminta Ditarik** bila harga yang dikutip berakhir/ditarik) → *Buat Versi Baru* → *Terbitkan Versi Terbaru*.

### Yang ikut disetujui
Yang disetujui bukan hanya isinya. **Website tujuan, kata kunci, dan versi berkas aset** ikut disetujui, jadi pilih website sebelum klik *Ajukan*. Sesudahnya:

| Yang diubah | Akibatnya |
|---|---|
| Mengurangi website tujuan | Boleh langsung. Mengembalikan website yang sudah disetujui juga boleh |
| Menambah website atau mengganti kata kunci | Perlu *Buat Versi Baru* |
| Aset diganti lalu disetujui ulang | Kontennya menjadi *Perlu Diperbarui*, halaman tayangnya *Usang* |

Versi yang disetujui sebelum aturan ini tetap sah. Keadaannya saat pembaruan dijadikan patokan. Yang dulu disetujui tanpa website boleh memilih websitenya satu kali.

Konten yang dipulihkan dari arsip kembali ke status terakhirnya: Ditulis, Disetujui, atau Ditarik. Versi yang sudah ditarik boleh diterbitkan lagi di alamat yang sama.

### Yang menahan dan yang hanya memperingatkan
**Jangan ditampilkan di sini.** Rencana ini ditulis per produk dan website di *Halaman Produk per Website*, beserta alasannya. Produk itu tidak bisa dijadwalkan, dijadwal ulang, disalin paketnya, atau dicatat terbit di website tersebut. Bila halamannya sedang tayang, statusnya langsung menjadi *Diminta Ditarik* dan penanggung jawab website mendapat tugas. Rencana yang dikembalikan ke *Harus tampil* membatalkan permintaan tarik itu, selama halamannya belum ditarik dan tidak ada sebab lain. Halaman yang harganya sudah berakhir tetap harus turun.

**Angka yang belum terverifikasi.** Bila isi konten menyebut angka teknis yang belum diverifikasi, konten, versi, dan publikasinya menampilkan produk dan angkanya. Setiap website punya pengaturannya sendiri di *Website ▸ Angka Belum Terverifikasi*:

| Pilihan | Akibatnya |
|---|---|
| **Peringatkan** (bawaan) | Tetap bisa terbit tanpa klik tambahan. Angkanya ikut tercatat di publikasinya |
| **Tahan** | Paketnya tidak bisa disalin dan tidak bisa dicatat terbit di website itu sampai angkanya diverifikasi |

Yang diperiksa hanya angka yang memang muncul di isinya. Artikel tanpa angka tidak diperingatkan. Halaman yang sudah tayang tidak pernah ditahan.

**Salin Paket Terbit** mengikuti aturan yang sama dari mana pun ditekan. Bila semua website tujuannya tertahan, penyalinan ditolak. Bila sebagian, pesannya menyebut website mana yang belum boleh.

**Jadwal yang tiba tetapi tertahan** memberi tugas ke penulisnya, sekali untuk tiap sebab.

Aset yang ada di tempat sampah atau sudah dihapus, dan produk yang diarsipkan, tetap diperiksa.

### Mengganti alamat halaman
Versi baru dari halaman yang sudah tayang memakai alamat yang sama. Untuk memindahkannya, buka publikasinya lalu klik **Ganti Alamat**:

- *Halamannya dipindah*: alamat lama disimpan sebagai **calon pengalihan 301**.
- *Alamatnya salah catat*: alamat lama tercatat, tetapi tidak perlu dialihkan.

Bila versi penggantinya masih terjadwal, alamat lamanya baru dicatat saat halaman barunya terbit. Alamat di *Halaman Produk per Website* boleh diubah langsung di daftarnya dan tetap tercatat.

Alamat yang sedang dipakai halaman lain ditolak, dan pesannya menyebut nama halamannya. Beberapa produk boleh berbagi satu alamat, misalnya halaman seri.

Semua pergantian ada di **Kehadiran Digital ▸ Riwayat Alamat**: alamat lama, alamat baru, siapa, kapan, dan sebabnya. Riwayat ini tidak bisa diubah atau dihapus siapa pun. Menghapus produk juga meninggalkan alamatnya di sini.

**Calon Pengalihan dihitung saat daftar dibuka.** Alamat yang kini dipakai lagi tidak ikut, dan halaman yang berpindah beberapa kali langsung diarahkan ke alamat terakhirnya (kolom *Dialihkan Ke*). Pengalihannya sendiri masih dipasang manual di website.

### Kapan publikasi ditolak
Diperiksa langsung dari data saat ajukan, setujui, jadwalkan, dan catat terbit (tidak menunggu antrean peristiwa): produk diblokir atau bukan Disetujui/Aktif; revisi spesifikasi berbeda dari yang diperiksa; versi penawaran yang dikutip tidak lagi aktif; aset tidak disetujui atau ditandai usang; versi konten bukan lagi yang disetujui. Isi yang memuat angka harga (Rp/IDR/USD) wajib memilih versi penawaran.

Penolakan saat *Catat Terbit* tampil sebagai pemberitahuan merah (bukan dialog galat) supaya tanda "Perlu Diperbarui" tersimpan.

## 3. Pemeriksa tautan
Terjadwal tiap jam; setiap URL diperiksa paling banyak sekali per 24 jam (40 URL per putaran, yang paling lama lebih dulu), atau manual lewat *Periksa Sekarang*.

Pengaman terhadap SSRF:
- hanya `http`/`https`, port bawaan, tanpa nama pengguna, dan domain harus sama dengan website terdaftar (`www.` dianggap sama; subdomain lain dianggap website lain);
- alamat IP, `localhost`, dan akhiran jaringan internal tidak dapat didaftarkan;
- bila salah satu hasil DNS bukan alamat publik (privat, loopback, link-local, CGNAT, multicast, IPv6 pembungkus IPv4), permintaan tidak dikirim;
- sambungan dibuat ke alamat yang sudah diperiksa (menutup DNS rebinding); sertifikat diverifikasi terhadap nama domain;
- pengalihan diikuti paling banyak 3 kali dan **diperiksa ulang** seluruhnya;
- isi halaman tidak diunduh; batas waktu 8 detik per operasi dan 15 detik per permintaan.

Hasil: 404/410, domain mengarah ke alamat internal, dan pengalihan ke luar domain → **rusak** seketika; galat lain (5xx, 403, waktu habis, sertifikat, DNS gagal) → rusak setelah dua kali berturut-turut; 429 diabaikan. Tautan rusak membuat tugas untuk penanggung jawab website.

## 4. Peran
| Peran | Boleh |
|---|---|
| PI — Pengguna Dasar | membaca konten, publikasi, website, Peta Kehadiran |
| PI — Konten & Web | menulis, mengajukan, menjadwalkan, mencatat URL/terbit, memeriksa tautan, menarik |
| PI — Manajer Konten & Web | ditambah: menyetujui konten, mendaftarkan website |
| PI — Admin Tata Kelola | mengelola website |
| PI — Konten & Web | ditambah: mengganti alamat, melihat Riwayat Alamat, menulis rencana tampil dan alasannya |
| PI — Manajer Konten & Web | ditambah: memilih *Peringatkan* atau *Tahan* untuk tiap website |
| PI — Admin Tata Kelola | ditambah: melihat Riwayat Alamat |

Paket peran: Staf Penjualan & Pemasaran → PI Konten; Administrator ClickERP → Manajer Konten. Asisten AI tidak boleh menulis ke model modul ini.

## 5. Keputusan yang diambil saat membangun (koreksi bila keliru)
| # | Hal | Keputusan |
|---|---|---|
| 1 | Dependensi | `pi_core`, `pi_dossier`, `pi_creative`, `clickerp_knowledge`. `utm`/`link_tracker` (Integration Matrix) belum dipakai; tautan konten ↔ baris inquiry belum ada |
| 2 | Revisi spesifikasi & penawaran | Disimpan per produk (satu konten bisa banyak produk) dan banyak versi penawaran, bukan satu nilai |
| 3 | URL halaman produk | Di `pi.product.website.url` (di blueprint: `canonical_url`); selalu divalidasi terhadap domain website |
| 4 | `base_url` | `http` diterima selain `https` |
| 5 | Galat sesaat | Rusak setelah dua kali gagal; 404/410 seketika |
| 6 | Aset tanpa hak guna | Tidak menahan publikasi (DK-16) |
| 7 | Tugas | Memakai orkestrator & templat tugas Studio Kreatif; proyek "Konten & Web" |
| 8 | Publikasi terjadwal versi lama | Dialihkan ke versi terbaru yang disetujui, bukan dibuat baris kedua |
| 9 | Angka belum terverifikasi | Diperiksa dari spesifikasi produk yang nilainya muncul di isi. Angka di isi yang tidak ada di spesifikasi tidak bisa dikenali |
| 10 | Larangan tampil yang sudah dilanggar sebelum pembaruan | Tidak ditarik otomatis; disebut di Insights supaya diputuskan orang |
| 11 | Website tujuan kosong saat diajukan | Boleh, misalnya untuk media sosial. Layar mengingatkan, dan penjadwalannya nanti perlu versi baru |
| 12 | Beberapa produk di satu alamat | Boleh. Yang ditolak alamat milik konten lain, atau milik produk yang tidak dibahas konten itu |
| 13 | Penggabungan produk | Spesifikasi dianggap sejalan bila tidak ada atribut yang nilainya bertentangan. Atribut yang hanya dimiliki satu produk bukan pertentangan |

## 6. Belum dibangun / keterbatasan
- Konektor CMS, Search Console/Analytics, pengiriman otomatis ke website (Fase 8); performa/trafik tampil "belum tersedia".
- Bantuan AI menyusun tulisan. Fase 7 hanya menyediakan alat ide konten baca-saja.
- Pemeriksa tautan hanya memeriksa apakah halaman bisa dibuka, bukan apakah isinya sama dengan versi yang disetujui.
- Pemeriksa tautan **tidak memakai proxy**; server yang hanya bisa keluar lewat proxy akan melihat semua tautan gagal.
- Pencarian DNS memakai batas waktu sistem operasi, bukan batas waktu modul.
- Kalender belum memisahkan jalur per website (UI/UX §11); Peta Kehadiran belum punya aksi perbarui/tarik langsung dari sel (lewat rekaman publikasi).
- Konten yang ditandai Perlu Diperbarui tetap perlu versi baru walau penyebabnya kemudian hilang (mis. blokir produk dibuka).
- Belum diukur: kinerja Peta Kehadiran pada ribuan produk.
- Pengalihan 301 belum dikirim ke website. Riwayat Alamat adalah daftarnya.
- Alamat lama dari sebelum pembaruan ini hanya ada di publikasi yang berstatus *Ditarik*, tidak ikut masuk Riwayat Alamat.
- Kemampuan ukur (`pi.product.capability`) belum ikut diperiksa sebagai angka teknis.

## 7. Uji manual di peramban — **SEBAGIAN**
Pada 2026-12-22 semua layar modul ini dibuka di peramban dan tampil tanpa galat server (tanpa menyimpan data). Alur tulis → setujui → terbit dan pemeriksaan tautan sungguhan belum dicoba.

| # | Langkah | Yang harus terlihat |
|---|---|---|
| 1 | Kehadiran Digital ▸ Website (kosong), sebagai Manajer Konten | "Belum ada website terdaftar"; Baru → simpan `https://…`; `http://localhost` ditolak dengan pesan |
| 2 | Tempel Daftar URL: tiga baris (sah, domain tak terdaftar, tanpa URL) → Baca → Simpan | hasil per baris dengan keyakinan dan keterangan; hanya yang sah tersimpan |
| 3 | Konten ▸ Ide Konten: pilih produk → Cari Ide → centang → Buat Konten | ide dari aplikasi/FAQ/artikel; konten berstatus Ide dengan banner "Ide baru…" |
| 4 | Konten: Mulai Menulis → Buka Isi → tulis → Ajukan | tab Fakta Produk; kerangka berisi spesifikasi terverifikasi; status Ditinjau |
| 5 | Sebagai Manajer Konten: Persetujuan → Setujui | konten Disetujui; penulis tidak dapat menyetujui sendiri |
| 6 | Pilih Website Tujuan → Jadwalkan → Salin Paket Terbit → Buka Publikasi → cocokkan URL → Catat Terbit | status Terbit |
| 7 | Product 360° ▸ Digital dan Pemasaran; form produk | semua website + URL, versi, status; tombol Website dan Konten |
| 8 | Ubah spesifikasi produk, tunggu antrean peristiwa (≤ 5 menit) | konten Perlu Diperbarui (banner), publikasi Usang, tombol Terbitkan Versi Terbaru |
| 9 | Coba Catat Terbit setelah sumber berubah | pemberitahuan merah "Publikasi ditolak" |
| 10 | Kalender Konten | konten muncul pada tanggal rencana; tarik ke tanggal lain tersimpan |
| 11 | Peta Kehadiran: cari, saring, klik sel | matriks, lencana, panel rincian; konsol tanpa galat merah |
| 12 | Periksa Tautan Sekarang pada website sungguhan | status HTTP terisi; URL salah menjadi Tautan Rusak |

Butir 11 dan 12 paling penting: Peta Kehadiran sudah tampil dalam keadaan kosong; sambungan HTTPS sungguhan **belum** pernah dijalankan.

## 8. Hasil uji otomatis (2026-12-22)
`0 failed, 0 error(s) of 1119 tests` (regresi penuh seluruh modul ClickERP, database kosong `clickerp_c6_full3`, bahasa Indonesia).

Baris `ERROR: duplicate key ... / violates check constraint` di log berasal dari tes kendala yang memang disengaja. Pada regresi sebelumnya (`clickerp_c6_full2`), `clickerp_planning` `test_backend_bundle_contains_grid` sekali gagal karena kehabisan waktu memuat bundel aset; pada ulangan lulus.

Modul ini: 36 tes, ditambah 1 tes ujung ke ujung di `clickerp_roles`. Tidak ada tes yang membuat permintaan jaringan sungguhan.
