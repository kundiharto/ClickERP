# Keamanan data SDM

Siapa yang boleh melihat dan mengubah apa, serta cara memasang dan mengganti kunci sandinya.

[← Kembali ke dokumen](../README.md) · [Peran dan izin](../IZIN_DAN_PERAN.md) · [Pemilik data](DATA_OWNERSHIP.md)

## Kemampuan dan pemegangnya

| Kemampuan | Diperiksa lewat | Bisa diatur |
|---|---|---|
| `hcm.view_self` | Karyawan milik akun yang masuk | tidak |
| `hcm.view_team_schedule` | Atasan di data karyawan | tidak |
| `hcm.approve_team_requests` | Atasan, penyetuju di data karyawan, atau penggantinya | tidak |
| `hcm.manage_core_hr`, `hcm.manage_assets` | Petugas Karyawan | tidak |
| `hcm.view_sensitive_pii` | Kebijakan SDM | ya |
| `hcm.approve_bank_change` | Kebijakan SDM | ya |
| `hcm.approve_payroll` | Kebijakan SDM. Pay run hanya terbuka bagi kelompok **Pemeriksa Gaji**, yang terisi sendiri saat gaji dikirim, dan hanya yang diserahkan kepadanya | ya |
| `hcm.approve_manpower`, `hcm.calibrate_review` | Kebijakan SDM | ya |
| `hcm.read_pulse_comment` | Kebijakan SDM | ya |
| `hcm.manage_policies`, `hcm.view_audit_logs` | Administrator Karyawan | tidak |

Hak diperiksa di server untuk setiap permintaan. Menyembunyikan tombol hanya membantu pengguna.

## Aturan yang selalu berlaku

- Tidak ada yang memutuskan cuti, lembur, koreksi absen, atau rekeningnya sendiri. Rantai pengganti yang kembali ke pengajunya ditolak.
- Satu perusahaan tidak melihat data SDM perusahaan lain, juga lewat pencarian dan API.
- Nilai data pribadi tidak pernah masuk ke Jejak Akses, riwayat perubahan, atau catatan server.
- Jejak Akses tidak bisa diubah atau dihapus lewat aplikasi.
- Asisten AI, Sambungan Aplikasi AI, dan WhatsApp menolak semua data `hcm.*`.
- Isi CSV yang diawali tanda rumus dinetralkan sebelum diunduh kembali.

## Survei tanpa nama

- Tabel jawaban tidak punya kolom karyawan, pengguna, waktu, alamat jaringan, atau perangkat, dan tidak bisa dibuka siapa pun lewat aplikasi, termasuk Administrator.
- Batas lima penjawab diperiksa database dan tidak bisa diturunkan. Kelompok ditetapkan saat survei dibuka, jadi tidak ada saringan yang bisa mengecilkannya.
- Kelompok yang masih bisa dihitung dari selisih ikut disembunyikan. Bila penjawabnya kurang, jawaban dan komentarnya dihapus.
- **Yang tidak dijamin:** orang yang menguasai server bisa memantau database selama survei berjalan atau membandingkan cadangannya. Catatan akses server mencatat siapa membuka halaman.

## Bantuan AI

Mati sampai `ENABLE_AI_HCM_ASSIST=true` di server dan pilihan di Kebijakan SDM sama-sama menyala. Berkas diperiksa jenis, ukuran, dan jumlah halamannya. Data pribadi yang dikenali dibuang, isi dokumen dipagari dengan penanda acak, dan jawaban AI disaring menurut bentuk yang diminta, sehingga nilai atau keputusan yang diselipkan dibuang. Hasilnya draf yang disimpan orang.

## Kunci sandi

AES-256-GCM dengan nomor versi kunci di setiap nilai. Kuncinya hanya dibaca dari lingkungan server dan tidak disimpan di database.

**Memasang**

1. Cadangkan database.
2. Isi `HCM_ENCRYPTION_KEY` di `.env` mengikuti contoh di `.env.example`. Simpan salinannya terpisah dari cadangan database.
3. Nyalakan ulang server, lalu buka **Kebijakan SDM ▸ Data Pribadi** dan klik **Aktifkan Sandi** sebagai Administrator.

**Mengganti kunci**

1. Tulis kunci baru di depan, lalu kunci lama: `v2:…,v1:…`.
2. Nyalakan ulang server, lalu sandikan ulang dari layar yang sama.
3. Hapus kunci lama setelah layarnya menyebut tidak ada lagi data dengan kunci lama. Cadangan database yang lebih tua tetap memerlukan kunci lama.

**Kunci hilang?** Data pribadi tidak bisa dibaca atau diubah sampai kuncinya kembali. Bagian lain tetap berjalan. Dengan `HCM_ENCRYPTION_STRICT=1` server menolak menyala.

## Batasnya

- Orang yang menguasai server, dan dengan begitu juga kuncinya, bisa membaca semuanya.
- Nomor rekening dan status PTKP tidak bersandi di database.
- Data bersandi tidak bisa dicari menurut isinya.
- Lokasi absen berasal dari perangkat karyawan.
- Kepatuhan UU Pelindungan Data Pribadi juga menuntut hal di luar aplikasi, misalnya dasar pemrosesan dan pemberitahuan ke karyawan. Mintakan pendapat ahlinya.
