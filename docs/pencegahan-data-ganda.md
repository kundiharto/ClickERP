# Mencegah Data Ganda

[← Kembali ke daftar dokumen](README.md)

Saat Anda mengetik, sistem mencari data yang sama dan menampilkannya di atas formulir. Klik namanya untuk membuka data itu di jendela terpisah; isian Anda tidak hilang. Tidak ada tombol atau isian tambahan.

- **Kuning**: mungkin sama. Periksa, lalu simpan seperti biasa bila memang berbeda.
- **Merah**: nomor resminya pasti sama, jadi tidak bisa disimpan atau dikonfirmasi. Peringatannya menyebut jalan keluarnya.

Data yang tidak boleh Anda buka hanya disebut pemegangnya, tanpa judul dan tautan.

Modul: `clickerp_duplicate_guard`, kecuali yang disebut lain di bawah.

## Yang dijaga

| Data | Diperingatkan | Ditahan |
|---|---|---|
| **Tagihan vendor** | Pemasok sama dan nomornya sama atau hanya beda tanda baca; atau tanggal dan nilainya sama | Pemasok, nomor, dan tanggalnya sama: saat disimpan dan dikonfirmasi |
| **Faktur Pajak masukan** (tagihan dan nota kredit vendor) | Nomor seri sama dari pemasok yang sama, karena satu faktur pajak gabungan boleh mencakup beberapa tagihan; atau serinya sama dengan kode berbeda, misalnya faktur pengganti | Nomor seri sama dari pemasok lain, atau dari pemasok yang sama dengan nomor tagihan yang sama |
| **Penawaran dan pesanan** | Nomor PO pelanggan yang sama atau mirip, termasuk dari kontak lain di perusahaan yang sama | Saat dikonfirmasi, bila sudah ada pesanan terkonfirmasi dengan barang dan jumlah yang sama, dan nomor PO-nya sama atau hanya beda tanda baca dan spasi |
| **Order pembelian yang sudah ditagih penuh** | – | **Buat Tagihan** tidak lagi membuat tagihan bernilai nol; tagihan yang sudah ada disebutkan |
| **Lead dan peluang** | Pelanggan sama dan kebutuhannya sama, selama masih terbuka | Tidak pernah |
| **Inquiry** | Pelanggan sama dan ada barang yang sama, selama masih terbuka | Tidak pernah |
| **Karyawan** | Email kerja sama; atau NIK milik karyawan yang sudah diarsipkan | NIK sama di perusahaan yang sama |
| **Rekening bank** | Nomor rekening yang sudah dimiliki pihak lain | Nomor dan pemilik sama (oleh sistem inti) |
| **Aset** | Kode mirip; atau nama, nilai, dan tanggal perolehannya sama | Kode aset sama |
| **Kontak** | Nama, alamat, atau situs yang mirip | Telepon atau email yang sudah dipakai. [Panduan](partner-dedupe-and-places.md) |
| **Produk dan kategori** | Nama yang sama atau hampir sama, lewat **Produk Ganda**. [Panduan](duplikat-produk.md) | Nomor part, merek dan model, atau kode yang sama |

Yang sengaja tidak dianggap ganda:

- tagihan dengan nomor sama di tahun lain, dan tagihan yang sudah dibatalkan atau dibalik penuh;
- nota kredit vendor yang memakai nomor seri Faktur Pajak tagihan asalnya;
- satu PO yang dipecah menjadi beberapa penawaran. Bila kiriman kedua memang isinya sama, bedakan nomornya, misalnya `PO-15 kiriman 2`;
- isian PO tanpa angka, misalnya "via WhatsApp";
- permintaan yang ukurannya berbeda (`Trafo 100 kVA` dan `Trafo 250 kVA`);
- beberapa unit aset dari satu baris tagihan;
- klaim biaya karyawan dengan uraian yang sama ("Hotel satu malam") tetapi tanggal atau nilainya berbeda. Bila ketiganya sama, muncul peringatan, tetapi tetap bisa dikonfirmasi.

## Simpan dua kali dan impor berulang

| Kejadian | Yang terjadi sekarang |
|---|---|
| Tombol Simpan diklik dua kali | Sudah dicegah sistem inti: tombolnya mati selama menyimpan |
| Koneksi putus setelah data tersimpan, lalu dikirim ulang | Data yang pertama yang dipakai; tidak dibuat data baru. Bila isinya sempat diubah, sistem menyebut data yang sudah tersimpan |
| Dua orang menyimpan nomor resmi yang sama pada saat bersamaan | Hanya yang pertama tersimpan; yang kedua mendapat peringatan |
| Berkas yang sama persis diimpor lagi | Ditahan selama data hasil impor pertama masih ada. Impor yang memperbarui data lewat kolom ID dan hitung stok tetap boleh diulang |
| Tombol Kirim di formulir tiket publik diklik dua kali | Masuk ke tiket yang sama (`clickerp_helpdesk`) |
| Beberapa tamu memesan jam janji temu yang sama pada saat bersamaan | Hanya satu yang dapat; yang lain diminta memilih jam lain (`clickerp_appointment`) |

## Yang sudah dijaga sebelumnya

Bagian ini tidak dibangun ulang.

| Data | Penjaga |
|---|---|
| Faktur pelanggan, pembayaran, pengeluaran | Sistem inti memperingatkan bila pihak, tanggal, dan nilainya sama |
| Pesanan pembelian | Sistem inti memperingatkan setelah disimpan bila nomor referensi pemasoknya sama persis |
| Kartu (badge) karyawan; satu pengguna untuk satu karyawan | Sistem inti menolak |
| Nomor seri peralatan, pelat kendaraan, lot dan serial, kode jurnal | Sistem inti menolak |
| Nomor penawaran pemasok | `clickerp_pi_sourcing` menolak |
| Mutasi bank yang diimpor ulang | `clickerp_bank_import` melewati baris yang sudah ada, dan database menolak bila dua impor berjalan bersamaan |
| Dokumen dengan isi berkas yang sama | `clickerp_documents` |
| Pesan WhatsApp dan tindakan Insights yang terkirim ulang | Kunci unik di `clickerp_wa_hub` dan `clickerp_insights` |
| Tagihan yang mirip setelah tersimpan | Anomali *dugaan tagihan ganda* di `clickerp_ai_native` |

## Batasan

- **Proses otomatis tidak ditahan**: tagihan dari email, tugas terjadwal, dan persetujuan pelanggan lewat portal tetap jalan. Tagihan ganda dari jalur itu tertangkap saat dikonfirmasi pengguna.
- Data ganda yang sudah ada tidak diubah. Data itu tetap bisa disunting, asal nomor resminya tidak ikut diubah.
- Kecocokan isi lead dan Inquiry dihitung dari kata yang sama, jadi singkatan dan padanan kata ("AC" dan "pendingin ruangan") tidak dikenali.
- Impor yang isinya sedikit berbeda dianggap berkas baru. Baris dengan nomor resmi yang sama tetap ditahan.
- **Belum dijaga**: nomor seri Faktur Pajak keluaran pada faktur pelanggan.
- Belum diuji pada data perusahaan sungguhan yang besar.

## Untuk pengembang

Model baru cukup mewarisi mixin, lalu menaruh `<field name="clickerp_duplicates" widget="clickerp_duplicates" nolabel="1" class="w-100"/>` sebelum `<sheet>`:

```python
class Contoh(models.Model):
    _name = 'contoh.dokumen'
    _inherit = ['clickerp.duplicate.mixin', 'contoh.dokumen']   # mixin selalu lebih dulu

    _duplicate_depends = ('nomor', 'company_id')    # isian yang memicu pencarian ulang
    _duplicate_hold_fields = ('nomor',)             # kosongkan bila cukup memperingatkan

    def _duplicate_matches(self):
        same = self._duplicate_same_number('nomor', self.nomor, [('id', '!=', self._origin.id), ('company_id', '=', self.company_id.id)])
        return [Match(record, self.env._('nomor sama'), True) for record in same]   # True: pasti sama, ditahan

    def _duplicate_keys(self):                      # mencegah dua orang menyimpannya bersamaan
        return [f'{self.company_id.id}|{self.nomor.strip().lower()}'] if self.nomor else []
```

Penahan hanya bekerja pada penyimpanan dari layar (`web_save`) dan impor, tidak pada kode yang memakai `create()` atau `sudo()`.

Menguji: `--test-tags /clickerp_duplicate_guard`, dan suite `@clickerp_duplicate_guard` di `/web/tests` untuk sisi browser.
