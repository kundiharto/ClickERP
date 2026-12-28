## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer Keuangan |
| **Dibantu oleh** | Direktur, yang menyetujui apa yang boleh diserahkan |
| **Dipakai saat** | Ada audit tahunan, permintaan bank, atau surat dari kantor pajak |
| **Yang harus sudah ada** | Surat permintaan yang menyebut periode dan data yang diminta |
| **Hasil akhir** | Satu folder berisi semua yang diminta, dan catatan apa yang sudah diserahkan |

## 2. Skenario Lapangan

Auditor datang dan meminta buku besar, faktur, dan kontrak. Setiap hari ada permintaan baru.

Supaya cepat, seseorang memberinya akun direksi. Auditor itu kini bisa membuka slip gaji semua orang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Neraca Saldo**, pilih tahun lalu, lalu klik **Ekspor XLSX**.
2. Buka **Audit Trail** dan saring satu minggu. Lihat siapa mengubah apa. Keduanya tidak mengubah data.

## 4. Langkah Penyelesaian & Titik Estafet

1. Baca suratnya. Catat periode, jenis data, dan tenggatnya. Untuk surat dari kantor pajak, hubungi konsultan pajak Anda **sebelum** menjawab apa pun.
2. Minta persetujuan direktur tentang apa yang diserahkan.
3. Pastikan bukunya sudah dikunci, supaya angkanya tidak berubah selama diperiksa. Caranya ada di [tutup tahun buku](/help/FIN-L4-04).
4. Minta administrator membuat akun untuk auditornya dengan peran **Auditor (hanya baca)**, lalu mengisi **Akses Berakhir**. Auditor membuka laporan dan jurnalnya sendiri, dan bisa mengekspornya.
5. Buat satu folder khusus di **Dokumen** untuk kontrak dan bukti yang diminta, lalu bagikan kepadanya. Untuk pihak yang tidak perlu akun, misalnya bank, cukup kirim hasil **Ekspor XLSX** atau **Cetak**.

> **Estafet ke bagian lain:** mintalah kontrak, sertifikat, dan bukti kirim dari pemiliknya, dengan tenggat dua hari lebih awal.

6. Catat setiap berkas yang diserahkan: tanggal, isinya, dan penerimanya. Bila ditanya siapa mengubah sebuah jurnal, jawab dari **Audit Trail**. Untuk rekening bank, harga, hak akses, dan data yang dihapus, jawab dari **Log Perubahan**.

## 5. Aturan & Guardrail di Balik Layar

- **Jangan memberi orang luar peran lain.** Hanya **Auditor (hanya baca)** yang dibuat untuk itu. Peran Direktur membuka slip gaji, dan peran Akuntan bisa mengubah pembukuan.
- **Auditor membaca pembukuan saja:** jurnal, faktur, pembayaran, laporan, aset, pinjaman, dan pajak. Ia tidak bisa menulis apa pun, dan tidak melihat penjualan, stok, atau data karyawan.
- **Gaji tampil sebagai satu angka.** Nama dan jumlah per orang disembunyikan dari auditor.
- **Aksesnya berakhir sendiri** pada tanggal **Akses Berakhir**, bawaannya 90 hari. Sesi yang masih terbuka ikut berhenti.
- **Audit Trail baru terkunci bila setelannya dinyalakan.** Bawaannya mati, sehingga catatannya masih bisa dihapus. Minta administrator menyalakan **Jejak Audit Terbatas** di pengaturan Akuntansi, jauh sebelum ada pemeriksaan.
- **Log Perubahan terbaca oleh auditor,** tanpa catatan tentang karyawan. Isinya tidak bisa diubah dari layar mana pun.
- **Data karyawan dan pelanggan dilindungi undang-undang.** Serahkan hanya yang diminta secara tertulis.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Angkanya beda dengan laporan yang dulu dikirim | Ada dokumen lama yang diposting setelahnya | Cari di **Audit Trail** sejak tanggal laporan itu, lalu jelaskan dengan tertulis |
| Fakturnya ribuan | Auditor meminta semuanya | Tawarkan contoh acak dari Buku Besar. Auditor biasanya memilih sendiri sampelnya |
| Pemeriksaannya belum selesai, tetapi aksesnya habis | Tanggal **Akses Berakhir** sudah lewat | Administrator mengaktifkan akunnya lagi dan memperbarui tanggalnya |
| Auditor tidak melihat dokumen yang diminta | Foldernya belum dibagikan | Tambahkan ia di **Izin** folder itu |
| Dokumen aslinya hilang | Hanya ada di email orang yang sudah keluar | Minta salinannya ke pelanggan atau pemasok, dan catat bahwa itu salinan |

## 7. Checklist Selesai dengan Benar

- [ ] Setelan **Jejak Audit Terbatas** sudah menyala.
- [ ] Semua berkas ada di satu folder, dengan daftar serah terimanya.
- [ ] Akun auditornya memakai peran **Auditor (hanya baca)** dan punya tanggal berakhir.
- [ ] Laporan yang diserahkan sama dengan yang tersimpan setelah tutup tahun.
