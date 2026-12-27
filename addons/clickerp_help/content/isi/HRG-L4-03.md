## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer SDM |
| **Dibantu oleh** | Keuangan, yang memakai kalendernya untuk gaji dan THR |
| **Dipakai saat** | Desember, setelah pemerintah menerbitkan daftar libur tahun depan |
| **Yang harus sudah ada** | Surat keputusan hari libur dan cuti bersama |
| **Hasil akhir** | Kalender dan jatah cuti tahun baru siap sebelum 1 Januari |

## 2. Skenario Lapangan

Bulan Januari ada tiga tanggal merah. Tidak ada yang mengisinya.

Saat gaji dihitung, semua orang tampak tidak hadir tiga hari, dan SDM membetulkannya satu per satu di hari gajian.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Libur Perusahaan** dan lihat daftar tahun ini.
2. Buka **Isi Hari Libur**, lalu tempel satu baris, misalnya **17 Agustus 2027 Hari Kemerdekaan**. Lihat hasil bacanya, lalu klik **Batal**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Salin daftar libur dari surat keputusannya. Satu baris satu tanggal, diikuti namanya.
2. Buka **Isi Hari Libur**, tempel daftarnya, lalu tulis nomor surat keputusannya.
3. Pilih perlakuan **cuti bersama**: menjadi libur, memotong cuti tahunan, atau tetap masuk. Ini keputusan perusahaan.
4. Periksa tabel hasil bacanya. Baris yang tidak terbaca disebutkan di layar. Betulkan, lalu klik **Simpan Hari Libur**.
5. Atur jatah cutinya. Pilih salah satu:
   - **Otomatis:** di **Kebijakan SDM**, tab **Cuti**, isi jenis cuti tahunan, jumlah harinya, dan nyalakan **Beri Hak Cuti Otomatis**.
   - **Manual:** di **Alokasi**, klik **Alokasi Kelompok Baru** untuk semua karyawan yang berhak.
6. Umumkan kalendernya, lalu periksa batas bayar THR yang ikut dihitung dari tanggal hari rayanya.

> **Estafet ke Keuangan:** kabari bahwa kalendernya sudah siap sebelum penggajian Januari dimulai.

## 5. Aturan & Guardrail di Balik Layar

- **Daftar libur nasional tidak terisi sendiri,** karena keputusannya terbit setiap tahun dan kadang direvisi.
- **Menempel ulang daftar yang sama aman.** Tanggal yang sudah ada diperbarui, bukan digandakan.
- **Hak cuti otomatis bawaannya mati.** Selama mati, jatahnya harus dibagikan sendiri.
- **Sisa cuti tahun lalu hanya terbawa bila diizinkan** di **Kebijakan SDM**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Ada baris yang tidak terbaca | Format tanggalnya tidak umum | Tulis seperti **1 Januari 2027 Tahun Baru** |
| Pemerintah menambah cuti bersama di tengah tahun | Keputusannya direvisi | Tempel tanggal tambahannya saja lewat **Isi Hari Libur** |
| Karyawan tidak bisa mengajukan cuti tahunan | Jatah tahun barunya belum diberikan | Kerjakan langkah 5 |
| Toko atau gudang tetap buka di tanggal merah | Jadwalnya berbeda | Biarkan liburnya tercatat, lalu atur orang yang masuk lewat jadwal shift dan lembur |

## 7. Checklist Selesai dengan Benar

- [ ] Semua tanggal merah tahun depan tampil di **Libur Perusahaan**.
- [ ] Satu karyawan contoh sudah punya jatah cuti tahun baru.
- [ ] Perlakuan cuti bersama sudah diumumkan.
