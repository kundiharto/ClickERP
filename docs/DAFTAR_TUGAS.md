# Daftar tugas ClickERP

Disusun 23 Desember 2026 dari temuan saat menulis tutorial, daftar kesenjangan, dan bagian "belum dibangun" di dokumen tiap modul. Hanya memuat modul yang **sudah ada**; aplikasi yang sama sekali baru ada di [KESENJANGAN.md](KESENJANGAN.md).

Keterangan bukti: **K** = masih terlihat di kode saat daftar ini disusun. **L** = terlihat di layar saat menulis tutorial, belum diulang. Ukuran: S (di bawah sehari), M (beberapa hari), L (lebih lama).

## Selesai
- Laporan mingguan ke penerbit perangkat lunak inti (data perusahaan, jumlah pengguna, daftar aplikasi) tidak lagi dikirim, termasuk pada instalasi lama.
- Zona waktu perusahaan dan karyawan yang keliru UTC: jam Planning, tenggat SLA Helpdesk, jadwal Otomasi Pemasaran, serta jam di email, halaman Janji Temu, dan laporan Layanan Lapangan.
- Kalender, Absensi, Cuti, Pengeluaran, dan formulir Karyawan bagi karyawan biasa.
- Domain email lead tidak lagi dikirim ke layanan pengayaan luar tanpa persetujuan Administrator.
- D1: pencocokan order, penerimaan, dan tagihan vendor (`clickerp_purchase_match`).
- D2: kurs harian otomatis (`clickerp_currency_rate`).
- D4 sebagian: foto struk menjadi draf pengeluaran (`clickerp_expense_ai`).
- A1–A13 dan A15: penagihan, aset, mutu, PLM, jadwal produksi, Dokumen, Knowledge, Otomasi Pemasaran, dossier, kontak ganda, langganan, tempel alamat, Inquiry.
- A14, A16, A17: halaman yang gagal sesaat setelah server menyala, pembatalan ECO oleh Supervisor, dan kota yang menempel dengan provinsinya. Bagian A selesai.
- A19: surat penagihan tingkat terakhir yang terkirim ulang setiap hari, dan hitungan hari Insights yang meleset sehari sebelum pukul 07.00 WIB.
- A18, A20, A21: tahap persetujuan ECO yang bisa dilewati, penagihan langganan yang terhenti tanpa kabar, dan Minta Persetujuan yang hanya memproses baris pertama.
- Proyek khusus anggota tim yang masih terlihat oleh Administrator Proyek yang bukan anggotanya.
- Panduan yang menyuruh semua orang menekan tombol, termasuk yang hanya boleh melihat, dan peringatan "nomor sama" yang keliru pada klaim biaya.
- B1–B8: paket peran dan hak akses, termasuk modal dan margin yang tertutup bagi Staf Penjualan.
- C1–C6: nama sistem inti, nama tombol di panduan, label dan email bawaan berbahasa Inggris, tema gelap, format angka dan tanggal, serta saringan bawaan.
- Sambungan aplikasi AI lewat MCP (`clickerp_mcp`); panduan di [mcp.md](mcp.md).
- Insights (`clickerp_insights`): rekomendasi per dokumen dengan alasan dan tindakan, Rule Studio, dan analitik; panduan di [insights/README.md](insights/README.md).
- Kinerja Kerja (`clickerp_performance`): SLA, nilai kinerja, beban kerja, dan peta hambatan; persetujuan berurutan dan delegasi.

- Proyek & Tugas (`clickerp_project`): Pekerjaan Saya yang terisi dari dokumen, tugas titipan, serta linimasa dan batas per tahap yang mati sejak awal; panduan di [kelola-kerja/README.md](kelola-kerja/README.md).
- Laporan Penjualan & Pemasaran (`clickerp_sales_marketing_report`): target, scorecard, laporan bulanan terkunci, dan dasbor eksekutif; panduan di [laporan-penjualan.md](laporan-penjualan.md).

## A. Cacat yang ditemukan 24 Desember 2026
| No | Masalah | Bukti | Ukuran |
|---|---|---|---|
| A22 | Tingkat penagihan pelanggan tidak dipisah per perusahaan: bila pengingat otomatis menyala di dua perusahaan, surat bisa berulang dan memuat faktur perusahaan lain | K | S–M |
| A23 | Menu Tindakan ▸ Minta Tanda Tangan dari daftar hanya memproses baris pertama | K | S |

## C. Teks dan tampilan
| No | Masalah | Bukti | Ukuran |
|---|---|---|---|
| C7 | Sebagian kecil pesan yang muncul dari dalam program masih berbahasa Inggris, misalnya konfirmasi menjalankan aksi | L | S |
| C8 | Gambar tutorial faktur dan produksi masih memperlihatkan nama tombol lama | K | S |
| C9 | Saat baris dipilih di jendela yang tidak lebar (sekitar 1.200 piksel), penunjuk halaman menutupi tombol Tindakan, misalnya di daftar pembelian | K | S |

## D. Bagian modul yang belum dibangun
| No | Modul | Yang belum ada | Ukuran |
|---|---|---|---|
| D3 | Penjualan | Komisi dan target sales, masuk ke slip gaji | M–L |
| D4 | Pengeluaran | Ganti biaya lewat slip gaji | S |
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
| D17 | Kurs | Kurs pajak mingguan dari Kementerian Keuangan untuk faktur pajak | S–M |
| D18 | Kinerja Kerja | Metrik percakapan OmniCRM (menunggu alamatnya dibuat di OmniCRM), laporan PDF | M |
| D20 | Laporan Penjualan | Isian pesaing pada penawaran yang kalah, saran di Insights saat target tertinggal, bab tutorial tersendiri dengan gambar | M |
| D19 | Proyek & Tugas | Usulan langkah oleh AI, edit massal di daftar lain, kalender untuk dokumen bertenggat | M |

## E. Perlu dicoba dengan layanan atau alat nyata
| No | Yang diuji | Yang diperlukan |
|---|---|---|
| E1 | Kirim email dan WhatsApp | Server email, nomor WhatsApp, alamat publik |
| E2 | Jawaban dan pembacaan dokumen oleh AI | Kunci penyedia AI |
| E3 | Pemindaian barcode di gudang | Pemindai atau ponsel |
| E4 | Tarif pajak, PPh 21, dan BPJS | Pemeriksaan konsultan pajak |
| E5 | Kecepatan dengan ribuan produk dan dokumen | Data uji besar |

## F. Menunggu keputusan pemilik
- Laporan Penjualan: apakah Direktur atau Pemilik perlu melihat laba kotor; bawaannya tidak.
- Target SLA, bobot KPI, dan ambang beban Kinerja Kerja; angka bawaannya hanya titik awal.
- Penyetuju harga dan diskon, serta angka margin dan lantai harga (D11, B3).
- Aturan komisi (D3).
- Apakah cuti tahunan perlu disetujui atasan; saat ini disetujui otomatis.

## Batas yang diketahui dari perbaikan zona waktu
Cuti dan tenggat SLA yang dibuat **sebelum** perbaikan tetap menyimpan jam lama. Batalkan lalu ajukan ulang cuti yang jamnya bergeser.
