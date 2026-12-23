# Daftar tugas ClickERP

Disusun 23 Desember 2026 dari temuan saat menulis tutorial, daftar kesenjangan, dan bagian "belum dibangun" di dokumen tiap modul. Hanya memuat modul yang **sudah ada**; aplikasi yang sama sekali baru ada di [KESENJANGAN.md](KESENJANGAN.md).

Keterangan bukti: **K** = masih terlihat di kode saat daftar ini disusun. **L** = terlihat di layar saat menulis tutorial, belum diulang. Ukuran: S (di bawah sehari), M (beberapa hari), L (lebih lama).

## Selesai
- Laporan mingguan ke penerbit perangkat lunak inti (data perusahaan, jumlah pengguna, daftar aplikasi) tidak lagi dikirim, termasuk pada instalasi lama.
- Zona waktu perusahaan dan karyawan yang keliru UTC: jam Planning, tenggat SLA Helpdesk, jadwal Otomasi Pemasaran, serta jam di email, halaman Janji Temu, dan laporan Layanan Lapangan.
- Kalender, Absensi, Cuti, Pengeluaran, dan formulir Karyawan bagi karyawan biasa.
- Domain email lead tidak lagi dikirim ke layanan pengayaan luar tanpa persetujuan Administrator.
- D1: pencocokan order, penerimaan, dan tagihan vendor (`clickerp_purchase_match`).

## A. Fitur yang gagal dipakai (kerjakan dulu)
| No | Modul | Masalah | Bukti | Ukuran |
|---|---|---|---|---|
| A1 | Tindak lanjut piutang | Pengingat ke pelanggan menampilkan kode HTML mentah, angka dan tanggal berformat asing | K | S |
| A2 | Aset | Aset baru gagal dibuka bila Akuntansi Analitik menyala | K | S |
| A3 | Mutu | Pemeriksaan wajib tidak menahan penyelesaian order produksi | K | M |
| A4 | PLM | Tombol Tahap Berikutnya tidak pernah tampil | K | S |
| A5 | PLM | Supervisor Produksi disuruh membuat revisi BoM, tetapi ditolak | L | S |
| A6 | Jadwal Produksi | Kosong dengan galat bila hanya ada work order yang selesai atau berjalan | K | S |
| A7 | Dokumen, Knowledge | Panel folder dan artikel induk selalu kosong | K | S |
| A8 | Otomasi Pemasaran | Tombol Tes di layar Alur Kerja memunculkan galat | L | S |
| A9 | Dossier | Tombol Verifikasi spesifikasi tidak bisa dijangkau dari layar | K | S |
| A10 | Dossier | Isian Cepat spesifikasi tampil tetapi tidak bisa dipakai Pembelian dan Verifikator Teknis | L | S |
| A11 | Kontak | "Pakai data yang ada" memunculkan jendela galat; peringatan duplikat tetap muncul untuk kontak yang sudah dipilih | L | S |
| A12 | Langganan | Gangguan sesaat saat penagihan malam membuat kontrak dilewati seterusnya | K | S |
| A13 | Alamat, Inquiry | Tempel alamat bisa salah provinsi; "2 unit … 20 liter" terbaca 20 liter | L | S |
| A14 | Email Marketing | Dua gambar pola gagal dimuat | L | S |
| A15 | Tes | `clickerp_roles` · `test_lead_to_order` gagal pada data harian: Penawaran Cepat memberi 1.000, tes mengharapkan 500. Dugaan: pembulatan harga ke 1.000 | K | S |

## B. Hak akses dan paket peran
| No | Masalah | Bukti | Ukuran |
|---|---|---|---|
| B1 | Staf Penjualan melihat modal dan margin, bertentangan dengan aturan harga | L | M |
| B2 | Hak Langganan tidak ada di paket peran mana pun, jadi Tagih Sekarang dan Plan tidak terlihat | K | S |
| B3 | Penyetuju harga dan penyetuju diskon tidak ada di paket peran | K | S |
| B4 | Atasan tidak otomatis bisa menyetujui pengeluaran bawahan | K | S |
| B5 | Manajer SDM tanpa hak Perekrutan dan Absensi; Staf SDM gagal memulai Pay Run | K / L | S |
| B6 | Akuntan tidak bisa menarik order pembelian ke tagihan | L | S |
| B7 | Administrator ClickERP tidak punya menu Pengaturan | L | S |
| B8 | Nama kontak yang diketik dikirim ke layanan pencarian luar tanpa persetujuan | L | S |

## C. Teks dan tampilan
| No | Masalah | Bukti | Ukuran |
|---|---|---|---|
| C1 | Nama sistem inti masih terbaca di beberapa pilihan, contoh isian, dan judul jendela | K | S |
| C2 | Panduan layar menyebut nama tombol yang berbeda dari tombolnya (faktur, pembelian, Helpdesk, Appraisal) | L | S |
| C3 | Label berbahasa Inggris di Manufaktur, Pengeluaran, pembayaran, dan email bawaan | L | M |
| C4 | Tema gelap: Product 360 berlatar putih, baris tercentang sulit dibaca | K / L | S |
| C5 | Format angka dan tanggal tidak seragam | L | S |
| C6 | Lead dari Inquiry tidak terlihat di Pipeline; saringan bawaan membuat Inventaris Fisik tampak kosong | L | S |

## D. Bagian modul yang belum dibangun
| No | Modul | Yang belum ada | Ukuran |
|---|---|---|---|
| D2 | Kurs | Kurs harian otomatis | S |
| D3 | Penjualan | Komisi dan target sales, masuk ke slip gaji | M–L |
| D4 | Pengeluaran | Foto struk menjadi draf; ganti biaya lewat slip gaji | S |
| D5 | Penggajian | Lembur dan kehadiran ke slip gaji, bukti potong 1721-A1, kirim slip lewat email | L |
| D6 | Helpdesk | Waktu tertahan tidak mengurangi SLA; retur, refund, dan perbaikan dari tiket | M |
| D7 | Janji Temu | Pengingat WhatsApp, pembayaran di muka, sinkron kalender luar | M |
| D8 | Planning | Portal jadwal karyawan, jadwal dari pesanan penjualan | M |
| D9 | Layanan Lapangan | Laporan PDF, peta rute | M |
| D10 | Tanda Tangan | Menaruh kolom langsung di atas PDF | M |
| D11 | Product Intelligence | Dampak perubahan harga ke penawaran terbuka, sinkron daftar harga, matriks persetujuan, pengecualian | L |
| D12 | Konten, Analitik | Sambungan ke website, Search Console, dan Analytics | L |
| D13 | WhatsApp | Kirim dari daftar, modul lain, panel ERP di OmniCRM | L |
| D14 | Bank | Rekonsiliasi mata uang asing, templat file bank per bank | M |
| D15 | Penilaian Kinerja | Laporan perkembangan keterampilan, pengingat umpan balik, PDF | M |
| D16 | Mutu, Perawatan | Lembar kerja pemeriksaan, sampling | M |

## E. Perlu dicoba dengan layanan atau alat nyata
| No | Yang diuji | Yang diperlukan |
|---|---|---|
| E1 | Kirim email dan WhatsApp | Server email, nomor WhatsApp, alamat publik |
| E2 | Jawaban dan pembacaan dokumen oleh AI | Kunci penyedia AI |
| E3 | Pemindaian barcode di gudang | Pemindai atau ponsel |
| E4 | Tarif pajak, PPh 21, dan BPJS | Pemeriksaan konsultan pajak |
| E5 | Kecepatan dengan ribuan produk dan dokumen | Data uji besar |

## F. Menunggu keputusan pemilik
- Penyetuju harga dan diskon, serta angka margin dan lantai harga (D11, B3).
- Aturan komisi (D3) dan sumber kurs (D2).
- Apakah cuti tahunan perlu disetujui atasan; saat ini disetujui otomatis.

## Batas yang diketahui dari perbaikan zona waktu
Cuti dan tenggat SLA yang dibuat **sebelum** perbaikan tetap menyimpan jam lama. Batalkan lalu ajukan ulang cuti yang jamnya bergeser.
