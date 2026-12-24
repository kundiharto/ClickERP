# Catatan keputusan: pengelolaan kerja

[← Proyek & Tugas](README.md)

Disusun 24 Desember 2026. ClickERP dibaca dari kodenya, lalu dibandingkan dengan 49 kemampuan yang lazim di aplikasi pengelolaan kerja. Hasilnya: 19 sudah ada, 16 ada sebagian, 4 ada tetapi belum tersambung, 4 belum ada, dan 6 tidak cocok untuk ERP.

> **Prinsip yang menang: orang cukup mengerjakan dokumennya.** Setelah tahap 1–3 dibangun, pemilik produk menilai fiturnya menambah klik: tugas harus ditandai sendiri, dan papan proyek harus dirawat. Karena itu daftar kerja kini terisi dari dokumen (nomor 3a), tugas selesai bersama dokumennya (1a), dan fitur perencanaan, hitungan kinerja, serta pengingat tugas dimatikan sejak awal (5, 6, 8, 9).

Kesimpulannya: yang paling kurang bukan papan atau laporan baru. Tugas belum menyatu dengan dokumen bisnis yang menjadi alasannya. Karena itu tahap pertama menyambungkan yang sudah ada.

Arti keputusan: **Pertahankan** (sudah cukup), **Perbaiki** (ada, kurang baik), **Sambungkan** (ada, belum terhubung), **Perluas** (mesin yang ada ditambah), **Bangun** (belum ada), **Lewati** (tidak dikerjakan sekarang).

## Yang dikerjakan

Nomor 1–13 sudah dibangun dan diuji. Nomor 14–16 (P2) belum dikerjakan. Nomor 17 cacat lama yang diusulkan sebagai pekerjaan terpisah.

Kolom **Lingkup** membedakan layanan bersama (satu mesin untuk banyak modul) dari pekerjaan khusus satu modul.

| No | Kemampuan | Keadaan awal | Keputusan dan alasan | Pemilik · lingkup | Modul lain yang untung | Risiko dan pencegahannya | Tampilan | Cara uji | Prioritas |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Tugas dari dokumen bisnis | Kolom asal sudah ada di tugas dan dipakai tiga pembuat tugas otomatis, tetapi tidak tampil di layar mana pun | **Sambungkan.** Kolom yang sama dipakai ulang, jadi tidak ada data ganda dan tugas lama langsung tertaut | `clickerp_project` · bersama (mixin) | 13 jenis dokumen penjualan, pembelian, keuangan, gudang, produksi, SDM, layanan, dan konten | Nama dokumen bocor lewat tugas: nama dihitung dengan hak pembacanya | Tombol di kepala formulir dokumen, tautan balik di tugas | Tes di 13 formulir; dokumen di luar hak akses | P0 |
| 1a | Tugas selesai bersama dokumennya | Pekerjaan yang sama ditandai dua kali | **Bangun.** Memakai akhir yang sesungguhnya, misalnya terkirim dan tertagih, bukan sekadar dikonfirmasi | `clickerp_project` · bersama (mixin) | 13 jenis dokumen | Pekerjaan susulan ikut tertutup: ada centang untuk mematikannya, dan tugas baru pada dokumen yang sudah tuntas tidak ikut | Satu centang yang sudah aktif | Tes tuntas, batal, dan susulan | P0 |
| 2 | Hak pelaksana | Pelaksana tanpa hak aplikasi Proyek hanya bisa membaca tugasnya sendiri | **Perbaiki.** Orang yang ditugasi harus bisa menyelesaikan tugasnya | `clickerp_project` · bersama | Semua peran | Hak terlalu lebar: hanya tugas miliknya, hanya isian tertentu, tidak bisa memindah proyek | Isian lain terkunci | Tes boleh dan tidak boleh per isian | P0 |
| 3 | Pekerjaan Saya | Aktivitas, tugas, dan persetujuan ada di tiga tempat | **Bangun.** Satu daftar untuk memulai hari, dibaca langsung dari sumbernya | `clickerp_project` · bersama | Semua peran | Menjadi salinan data: halaman ini tidak menyimpan apa pun | Kelompok waktu, selesai dan tunda satu klik | Tes isi per pengguna | P0 |
| 3a | Dokumen tampil sendiri di Pekerjaan Saya | Dokumen yang menunggu harus dicari di aplikasinya masing-masing | **Sambungkan.** Statusnya dibaca dari penerjemah status milik Kinerja Kerja, jadi tidak ada daftar kedua | `clickerp_roles` · bersama | Penjualan, pembelian, keuangan, layanan, konten | Daftar kebanjiran: hanya giliran sendiri, satu baris per dokumen, dan draf yang lama ditinggalkan dilewati | Baris berisi langkah berikutnya | Tes muncul dan hilang sendiri | P0 |
| 4 | Buat tugas cepat | Hanya dari aplikasi Proyek | **Bangun.** Satu isian wajib, dokumennya terisi sendiri | `clickerp_project` · bersama | 13 jenis dokumen | Pelaksana tidak bisa membuka dokumennya: diberi tahu sebelum disimpan | Formulir kecil di atas dokumen | Tes validasi dan standar zero-friction | P0 |
| 5 | Tugas sebagai beban kerja | Beban dihitung dari 14 proses, tetapi tugas proyek tidak ikut | **Sambungkan, mati sejak awal.** Dokumennya sudah dihitung; dinyalakan bila tim banyak bekerja lewat tugas | `clickerp_roles` → `clickerp_performance` · bersama | Atasan semua bagian | Pekerjaan terhitung dua kali: induk yang dipecah, tugas pribadi, dan tugas otomatis dari dokumen terukur dilewati | Layar Kinerja Kerja yang ada | Tes jam aktif, jeda, dan pengecualian | P0 |
| 6 | Pengingat tugas terlambat, tanpa pelaksana, dan terhambat | Rekomendasi belum mengenal tugas | **Sambungkan** ke mesin aturan yang ada, dijeda sejak awal | `clickerp_roles` → `clickerp_insights` · bersama | Semua peran | Terlalu banyak saran: batas per orang, tugas lapangan memakai aturannya sendiri | Laci rekomendasi yang ada | Contoh uji ya/tidak per aturan | P0 |
| 7 | Tindakan “Buat tugas” dari rekomendasi | Rekomendasi hanya bisa membuat aktivitas | **Perluas** daftar tindakan | `clickerp_roles` · bersama | Semua aturan rekomendasi | Melewati izin: memakai pintu pembuatan tugas yang sama | Tombol tindakan yang ada | Tes tindakan dan penolakannya | P1 |
| 8 | Batas pekerjaan per tahap | Tidak ada | **Bangun, mati sejak awal.** Peringatan saja, tidak memblokir | `clickerp_project` · khusus | – | Papan inti berubah: hanya kepala kolomnya yang diperluas | Angka dan warna di kepala kolom | Tes hitungan dan pemeriksaan di peramban | P1 |
| 9 | Linimasa tugas | Tidak ada. Jadwal batang hanya ada di produksi dan jadwal kerja | **Bangun, mati sejak awal.** Per proyek, memakai dependensi dan milestone yang ada | `clickerp_project` · khusus | – | Jadwal penerus ikut berantakan: bentrok ditandai, tidak digeser diam-diam | Batang yang bisa digeser | Tes tanggal dan hak; pemeriksaan di peramban | P1 |
| 10 | Pekerjaan mandek menurut kebiasaan | Sudah ada untuk pekerjaan terukur | **Sambungkan.** Berlaku otomatis bila nomor 5 dinyalakan | `clickerp_performance` · bersama | – | Contoh terlalu sedikit: baru tampil setelah 20 pekerjaan serupa | Layar yang ada | Tes yang ada | P1 |
| 11 | Status dan tombol persetujuan di dokumen | Tidak tampil di pesanan pembelian, batch pembayaran, penggajian, dan perubahan produk | **Perbaiki** lewat mixin persetujuan | `clickerp_approvals` · bersama | Pembelian, keuangan, SDM, produksi | Tombol ganda pada formulir yang sudah menampilkannya | Lencana status dan tombol yang seragam | Tes tampilan per dokumen | P1 |
| 12 | Saringan “Saya” dan “Terlambat” | Tidak seragam | **Perbaiki** di Tanda Tangan, Mutu, dan Janji Temu lebih dulu | tiap modul · khusus | – | Rendah | Saringan bawaan | Tes hasil saringan | P1 |
| 13 | Kabar ke penanggung jawab baru | Tidak ada di dokumen Product Intelligence | **Perbaiki** | `clickerp_pi_*` · khusus | – | Kabar berulang: hanya saat orangnya berganti | Kotak masuk | Tes satu kabar per pergantian | P1 |
| 14 | Usulan langkah oleh AI | Asisten AI bisa mengusulkan, tetapi tidak dari formulir tugas | **Perluas**, selalu ditinjau orang | `clickerp_ai` · bersama | – | Biaya dan hasil keliru: hanya mengisi draf | Tombol di formulir buat tugas | AI tiruan | P2 |
| 15 | Edit massal di daftar | Baru di Dokumen dan tugas | **Perbaiki** per modul, bukan untuk isian yang berakibat ke pembukuan | tiap modul · khusus | – | Perubahan besar tak sengaja | Daftar yang ada | Tes hak per isian | P2 |
| 16 | Kalender untuk dokumen bertenggat | Ada di tugas, janji temu, dan konten | **Perbaiki** di dokumen yang punya tenggat nyata | tiap modul · khusus | – | Rendah | Kalender bawaan | Tes tampilan | P2 |
| 17 | Perubahan produk melewati tahap persetujuan | Kartunya bisa digeser melewati tahap persetujuan | **Perbaiki** sebagai pekerjaan terpisah karena ini cacat, bukan fitur | `clickerp_plm` · khusus | Produksi | Perubahan yang sedang berjalan ikut tertahan | – | Tes perpindahan tahap | P0, terpisah |

## Yang dipertahankan

Sudah cukup baik, jadi tidak disentuh: subtugas dan milestone, papan kanban, tugas berulang, duplikat dan templat, kolom kustom, percakapan dan pengikut, portal pelanggan, sasaran dan KPI, dokumen dan pengetahuan, pembagian tiket otomatis, tanya data lewat AI, pemilahan tiket dan dugaan data ganda, dasbor per peran, palet perintah, formulir permintaan, keamanan proyek, jejak perubahan, impor data, dan SLA.

## Yang dilewati

| Kemampuan | Alasan | Ditinjau lagi bila |
|---|---|---|
| Sprint dan backlog | Belum ada tim yang memakai siklus kerja tetap | Ada tim yang memintanya |
| Poin perkiraan dan kecepatan tim | Beban sudah diukur dalam jam kerja nyata; ukuran kedua membingungkan | – |
| Rencana lintas proyek dan penjadwalan otomatis | Nilainya baru terasa pada banyak tim | Linimasa per proyek sudah rutin dipakai |
| Penyunting alur bebas untuk dokumen | Status dokumen menggerakkan stok dan pembukuan, jadi berisiko diubah lewat layar | – |
| Lembar waktu | Waktu dihitung dari dokumen; mengisi jam bertentangan dengan zero-friction | – |
| Nomor tugas | Dokumen bisnisnya sudah bernomor | – |
| Lajur mendatar di papan | Saringan dan pivot sudah menjawabnya | Papan dipakai lebih dari satu tim |
| Tanda terhambat dengan alasan | Tahap “Menunggu Pihak Lain” dan komentar sudah cukup | Alasannya perlu dilaporkan |
| Diagram aliran kumulatif | Waktu per tahap menjawab pertanyaan yang sama | – |
| Langganan hasil pencarian | Otomasi Studio bisa memberi tahu berkala | – |
| Rilis versi | Milestone dan perubahan produk (ECO) sudah tepat | – |
| Lingkungan uji dan pasar aplikasi | Dipasang sendiri; kebutuhan pengembang, bukan pengguna ERP | – |
