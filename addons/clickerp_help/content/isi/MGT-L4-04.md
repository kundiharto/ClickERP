## 1. Kartu Identitas

| | |
|---|---|
| **Diputuskan oleh** | Direksi |
| **Dipasang oleh** | Administrator |
| **Dijalankan oleh** | Pembelian sebagai pengaju, manajer sebagai penyetuju |
| **Dipakai saat** | Awal pemakaian, atau batasnya sudah tidak sesuai dengan nilai belanja sekarang |
| **Hasil akhir** | Order besar tidak bisa dikonfirmasi sebelum disetujui |

## 2. Skenario Lapangan

Order bernilai besar sudah dikirim ke pemasok saat Direksi baru mendengarnya. Membatalkannya berarti kehilangan uang muka, dan tidak ada yang tahu siapa yang mengizinkan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Dengan akun staf pembelian, buat order bernilai tepat di batasnya, lalu klik **Konfirmasi Order**. Pesannya menyebut persetujuan yang diperlukan.
2. Turunkan jumlahnya sampai di bawah batas, lalu konfirmasi lagi.
3. Naikkan lagi jumlahnya di order itu, lalu simpan. Pesannya menawarkan **Ajukan Kenaikan**. Klik **Tutup**, lalu buang perubahannya.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Direksi:** lihat nilai order beberapa bulan terakhir. Pilih batas yang menangkap order besar, bukan hampir semuanya.
2. **Direksi:** tunjuk sedikitnya dua penyetuju, dan tentukan berapa orang yang harus setuju.
3. **Administrator:** buka **Persetujuan ▸ Konfigurasi ▸ Kategori Persetujuan**. Di tab **Approver**, isi orangnya dan **Persetujuan Minimum**.
4. **Administrator:** buka **Gerbang Persetujuan**. Di baris **Order Pembelian**, pilih kategorinya, isi **Nominal Minimum** dan **Gabungkan (hari)**, misalnya 3, lalu nyalakan **Aktif**.
5. **Administrator:** coba dengan satu order di bawah batas dan satu di atasnya, memakai akun staf pembelian. Coba juga dua order kecil ke pemasok yang sama.
6. **Direksi:** sebulan sekali, periksa apakah batas dan jumlah harinya masih sesuai dengan nilai belanja.

> **Estafet ke Pembelian:** umumkan batasnya. Order yang kena batas menampilkan **Minta Persetujuan**, dan penyetuju melihatnya di **Persetujuan untuk Ditinjau**.

## 5. Aturan & Guardrail di Balik Layar

- **Nilai yang sama dengan batas sudah kena.** Yang dibandingkan adalah total order, termasuk pajaknya.
- **Order kecil ke pemasok yang sama bisa dijumlahkan.** Bila jumlah harinya diisi, order yang dikonfirmasi dalam rentang itu dinilai bersama, dan permintaannya menyebut order lainnya. 0 berarti dinilai satu per satu.
- **Yang sudah dilihat penyetuju tidak dinilai dua kali.** Itu berlaku untuk order yang disetujui sendiri dan yang disebut di permintaan order lain. Bila nilainya dinaikkan sesudah itu, ordernya dihitung lagi.
- **Batasnya tetap berlaku setelah order dikonfirmasi.** Kenaikan yang melewati batas, atau melewati nilai yang disetujui, ditolak saat disimpan. Pembelian mengajukannya lewat **Ajukan Kenaikan**.
- **Penyetuju boleh membetulkan ordernya.** Di tab **Yang Disetujui**, ia mengurangi jumlah, menurunkan harga, atau mengeluarkan barang dengan mengisi 0. Ordernya ikut berubah dan pembelinya dikabari. Apakah ia juga boleh menambah, diatur di tab **Approver** pada kategorinya.
- **Yang disetujui pada kenaikan adalah nilai tertingginya.** Barang di dalamnya boleh disesuaikan sampai nilai itu, jadi baca alasannya sebelum menyetujui. Order lain yang ikut digabung disebut di sana.
- **Mata uang asing dihitung ke rupiah lebih dulu.**
- **Nilai yang naik sebelum dikonfirmasi membatalkan persetujuannya.** Order itu perlu diajukan lagi. Nilai yang turun tetap sah.
- **Pengaju tidak bisa menyetujui permintaannya sendiri**, walaupun namanya ada di daftar penyetuju.
- **Batas dan penyetujunya hanya bisa diubah Administrator.** Nilai lama, nilai baru, dan pengubahnya tercatat di riwayat **Kategori Persetujuan**, dan para penyetujunya dikabari.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Permintaan menunggu berhari-hari | Penyetujunya cuti, dan tidak ada penggantinya | Tunjuk lebih dari satu penyetuju, dan alihkan sebelum cuti menurut [panduan pengalihan persetujuan](/help/MGT-L2-01) |
| Penyetuju membuat order sendiri, lalu tidak bisa menyetujuinya | Aturannya memang begitu | Penyetuju yang lain memutuskannya |
| Order kecil tiba-tiba perlu persetujuan | Digabung dengan order lain ke pemasok yang sama | Baca keterangan kuning di ordernya; order lainnya disebut di sana |
| Pembelian tidak bisa menaikkan harga order yang sudah dikonfirmasi | Nilai barunya belum disetujui | Pembelian mengklik **Ajukan Kenaikan**. Order diubah setelah disetujui |
| Hampir semua order perlu persetujuan | Batasnya terlalu rendah, atau jumlah harinya terlalu panjang | Naikkan batasnya atau perpendek harinya. Persetujuan yang terlalu sering biasanya tidak dibaca lagi |
| Tidak ada yang tahu kapan batasnya diubah | Riwayatnya ada di kategorinya, bukan di daftar gerbang | Buka **Kategori Persetujuan** yang dipakai gerbang itu, lalu baca riwayatnya. Perubahan sebelum 28 Desember 2026 tidak tercatat |

## 7. Checklist Selesai dengan Benar

- [ ] Order di atas batas berhenti saat dicoba dengan akun staf.
- [ ] Order yang sudah dikonfirmasi tidak bisa dinaikkan melewati batas dengan akun staf.
- [ ] Order di bawah batas tetap bisa dikonfirmasi tanpa menunggu.
- [ ] Dua order kecil ke pemasok yang sama berhenti di order kedua.
- [ ] Penyetujunya sedikitnya dua orang yang masih aktif.
