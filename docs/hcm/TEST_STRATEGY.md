# Pengujian SDM Terpadu

Yang diuji otomatis, cara menjalankannya, dan yang belum pernah dicoba di kondisi nyata.

[← Kembali ke dokumen](../README.md) · [Arsitektur](ARCHITECTURE.md)

| Kelompok | Tempatnya |
|---|---|
| Sandi, rotasi kunci, samaran, jejak akses, ekspor | `clickerp_hcm/tests` |
| Rekening dua orang, dokumen, aset, masuk dan keluar kerja, isolasi perusahaan | `clickerp_hcm/tests` |
| CSV, zona WIB, duplikat, koreksi, area, libur, hak cuti, pengganti | `clickerp_hcm_time/tests` |
| Kepegawaian Saya, termasuk mencoba data orang lain | `clickerp_hcm_time/tests/test_my_space.py` |
| Pengalihan pekerjaan lintas modul, peran, dashboard, Insights | `clickerp_roles/tests/test_hcm.py` |
| Rantai pengganti dan pengganti melingkar | `clickerp_approvals/tests` |
| Pemisahan tugas, kejanggalan, tarif, potret gaji, kasbon, klaim biaya | `clickerp_hcm_payroll/tests` |
| Tingkat komisi, pembagian, retur, penahanan, faktur yang tidak terbayar dua kali | `clickerp_hcm_commission/tests` |
| Bobot 100%, data kurang, kalibrasi, pemisahan waktu tunggu, beban, keahlian, usulan pelatihan | `clickerp_hcm_growth/tests` |
| Sumber penjualan, SLA, dan kepuasan pelanggan; alasan kalah | `clickerp_roles/tests/test_hcm_growth.py` |
| Urutan tahap, lembar wawancara, penerimaan yang diulang, bantuan AI mati, CV berisi perintah tersembunyi | `clickerp_hcm_recruit/tests` |
| Skema jawaban tanpa nama, batas lima orang, kelompok kecil, masa simpan komentar | `clickerp_hcm_insight/tests/test_pulse.py` |
| Simulasi tidak mengubah data, lima hal mingguan | `clickerp_hcm_insight/tests` |

Setiap aturan diuji dari dua sisi: yang boleh dan yang ditolak. Semua data ujinya fiktif.

```bash
odoo -d basis_uji -u clickerp_hcm,clickerp_hcm_time --test-enable --test-tags /clickerp_hcm,/clickerp_hcm_time --stop-after-init
```

`--test-tags` hanya menjalankan modul yang ikut di `-u` atau `-i`. Jangan memakai database yang sedang dipakai bekerja.

## Belum dicoba di kondisi nyata

- Berkas dari mesin absen sungguhan.
- Gaji dan komisi perusahaan yang sebenarnya. Tarif di tes hanya memeriksa cara hitungnya, bukan kebenaran peraturannya.
- Menyandikan database perusahaan yang besar.
- Lokasi absen dari ponsel di lapangan.
- Pengiriman email lewat server email sungguhan.
- Bantuan AI dengan penyedia sungguhan; tesnya memakai penyedia tiruan.
- Survei di perusahaan yang karyawannya banyak dan mengisi bersamaan.
