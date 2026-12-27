## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dipakai saat** | Tagihannya mencakup lebih dari satu bulan, misalnya sewa, asuransi, domain, atau lisensi |
| **Yang harus sudah ada** | Tagihan dari pemasok beserta masa berlakunya |
| **Hasil akhir** | Biayanya tercatat tiap bulan sesuai masa berlakunya |

## 2. Skenario Lapangan

Sewa kantor setahun dibayar di bulan Januari. Laba Januari tampak rugi besar, dan sebelas bulan berikutnya tampak terlalu bagus.

Akuntan lalu membuat jurnal pembagi tiap bulan dari catatan sendiri. Bulan Juli terlewat, dan baru ketahuan saat tutup tahun.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Beban Dibayar di Muka** untuk melihat yang sedang berjalan.
2. Buat satu **Tagihan** draf dengan satu baris, lalu tampilkan kolom **Mulai Penangguhan** dan **Akhir Penangguhan** dari ikon pengatur kolom di ujung kanan tabel.
3. Isi keduanya, tetapi jangan diposting. Hapus drafnya setelah selesai mencoba.

## 4. Langkah Penyelesaian & Titik Estafet

1. Catat tagihannya dari **Tagihan ▸ Baru**, dengan akun biaya yang sebenarnya, misalnya beban sewa.
2. Isi **Mulai Penangguhan** dan **Akhir Penangguhan** di barisnya sesuai masa berlakunya. Bila kolomnya tidak tampak, munculkan dari ikon pengatur kolom.
3. Klik **Konfirmasi**. Entri pembaginya langsung dibuat: satu entri memindahkan biayanya ke Biaya Dibayar Dimuka, lalu satu entri untuk tiap bulan.
4. Bayar tagihannya seperti biasa. Jadwal pembayarannya tidak memengaruhi pembagian biayanya.
5. Tiap akhir bulan, buka **Beban Dibayar di Muka** dan cocokkan sisanya.

## 5. Aturan & Guardrail di Balik Layar

- **Dibagi menurut masa berlakunya, bukan tanggal bayarnya.**
- **Entri bulan yang belum tiba tetap draf** sampai tanggalnya. Itu bukan kesalahan.
- **Entri yang seharusnya sudah berjalan tetapi masih draf menahan penutupan tahun.**
- **Akunnya sudah disiapkan di pengaturan perusahaan,** jadi tidak perlu dipilih tiap kali.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kolom penangguhannya tidak ada | Disembunyikan dari tabel | Klik ikon pengatur kolom di ujung kanan judul tabel, lalu centang keduanya |
| Tagihannya sudah diposting tanpa masa berlaku | Terlewat | Selama masanya belum ditutup, klik **Reset ke Draft**, isi tanggalnya, lalu konfirmasi lagi |
| Langganannya dihentikan di tengah jalan | Pemasok mengembalikan sisanya | Minta nota kredit, lalu periksa entri bulan berikutnya yang belum terposting bersama akuntan |
| Nilainya kecil, misalnya domain setahun | Tidak sebanding dengan pekerjaannya | Langsung biayakan. Sepakati batas nilainya sekali untuk seluruh perusahaan |

## 7. Checklist Selesai dengan Benar

- [ ] Biaya bulan ini hanya seperduabelas dari tagihan setahun.
- [ ] Sisanya tampil di **Beban Dibayar di Muka**.
