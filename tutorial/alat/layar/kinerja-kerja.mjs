// Bab Kinerja kerja: Fajar membaca nilainya dan meminta klarifikasi, Ratna memutuskan, membaca hambatan, membagi beban, mengunci periode, dan mendampingi.
// Titik awal: "aplikasi" ditambah alat/data/75_kinerja.py.
import { alur, baru, menuKiri, pastikan, pilih, potret, simpanForm, tombol } from './pustaka.mjs';
import { bukaBaris, gulirKe, isiKolom, menuLagi, sebagai, tab, tenang } from './bantu-app.mjs';
import { tanggal } from './bantu-kantor.mjs';

const hal_ = '.wp-page';
const kartu = (hal, judul) => hal.locator(`${hal_} .ck-card`, { has: hal.getByRole('heading', { name: judul, exact: true }) }).first();
const jendela = (hal) => hal.locator('.modal').last();
const tekanJendela = async (hal, nama) => {
  await jendela(hal).getByRole('button', { name: nama, exact: true }).click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await tenang(hal);
};
const isiJendela = (hal, kolom, nilai) => jendela(hal).locator(`div[name=${kolom}] input, div[name=${kolom}] textarea`).first().fill(nilai);
/** Isian pilihan di jendela: dropdown biasa atau kotak pilih. */
const pilihan = async (hal, kolom, teks, wadah = jendela(hal)) => {
  const kotak = wadah.locator(`div[name=${kolom}]`).first();
  if (await kotak.locator('select').count()) await kotak.locator('select').selectOption({ label: teks });
  else { await kotak.locator('input').first().click(); await hal.locator('.o_select_menu_menu, .o-dropdown--menu').getByText(teks, { exact: true }).first().click(); }
  await tenang(hal);
};
const catat = async (hal, judul, apa = '.o_action_manager', n = 1500) => console.log(`\n## ${judul}:`, (await hal.locator(apa).last().innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, n));
const BAGIAN = (process.env.BAGIAN ?? '12345678').split('');

await alur(async (hal) => {
  if (BAGIAN.includes('1')) { // Fajar membaca nilainya
    await sebagai(hal, 'fajar', 'Kinerja');
    await hal.waitForSelector('.wp-cards');
    await catat(hal, 'SAYA', undefined, 3500);
    await potret(hal, 'kinerja-kerja/01-saya', { tanda: [[hal.locator('.wp-notice').first(), 'dalam'], [kartu(hal, 'Kecepatan'), 'dalam'], [hal.locator('.wp-page select'), 'bawah']] });
    await hal.locator('.wp-table button', { hasText: 'AC ruang farmasi' }).first().click();
    await tenang(hal);
    await catat(hal, 'RINCI', undefined, 2500);
    await potret(hal, 'kinerja-kerja/02-rinci', { tanda: [[kartu(hal, 'Waktu aktif'), 'dalam'], [hal.getByRole('button', { name: 'Ajukan klarifikasi' }), 'bawah']] });
    await hal.getByRole('button', { name: 'Ajukan klarifikasi' }).click();
    await hal.waitForSelector('.modal');
    await tenang(hal);
    await pilihan(hal, 'kind', 'Keluarkan sebagian waktu');
    await isiJendela(hal, 'excluded_hours', '16:00');
    await isiJendela(hal, 'reason', 'Klinik tutup dua hari, 15 dan 16 Desember. Teknisi tidak boleh masuk.');
    await potret(hal, 'kinerja-kerja/03-klarifikasi', { tanda: [[jendela(hal).locator('div[name=kind]'), 'dalam'], [jendela(hal).locator('div[name=excluded_hours]'), 'dalam'], [jendela(hal).getByRole('button', { name: 'Simpan' }), 'bawah']] });
    await tekanJendela(hal, 'Simpan');
  }
  if (BAGIAN.includes('2')) { // Ratna memutuskan, lalu melihat tim
    await sebagai(hal, 'ratna', 'Kinerja');
    await menuLagi(hal, 'Pekerjaan', 'Klarifikasi dan Koreksi');
    await bukaBaris(hal, 'AC ruang farmasi');
    await isiKolom(hal, 'decision_note', 'Cocok dengan surat pemberitahuan klinik.');
    await catat(hal, 'PUTUSAN');
    await potret(hal, 'kinerja-kerja/04-putusan', { tanda: [[tombol(hal, 'Setujui'), 'bawah'], [hal.locator('.o_form_view [name=decision_note]').first(), 'bawah']] });
    await tombol(hal, 'Setujui').click();
    await hal.waitForSelector('.modal');
    await catat(hal, 'TANYA', '.modal');
    await jendela(hal).locator('.btn-primary').first().click();
    await hal.waitForSelector('.modal', { state: 'detached' });
    await tenang(hal);
    await pastikan(hal, '.o_form_view', ['Disetujui', 'Ratna Wijaya']);
    await catat(hal, 'SETELAH');
    await menuLagi(hal, 'Tim', 'Anggota Tim');
    await hal.waitForSelector('.wp-table');
    await hal.getByRole('button', { name: 'Hitung ulang' }).click();
    await hal.getByRole('button', { name: 'Hitung ulang' }).waitFor();
    await tenang(hal);
    await catat(hal, 'TIM', undefined, 3500);
    await hal.locator('.o_notification_close').first().click().catch(() => {});
    await gulirKe(hal, kartu(hal, 'Anggota tim'));
    await potret(hal, 'kinerja-kerja/05-tim', { tanda: [[kartu(hal, 'Anggota tim').locator('tr', { hasText: 'Fajar' }), 'kanan']] });
    await menuLagi(hal, 'Tim', 'Peta Hambatan');
    await hal.waitForSelector('.wp-clusters');
    await tenang(hal);
    await catat(hal, 'PETA', undefined, 3000);
    await potret(hal, 'kinerja-kerja/06-hambatan', { tanda: [[kartu(hal, 'Proses Menunggu'), 'dalam'], [kartu(hal, 'Perlu Pendampingan'), 'dalam']] });
  }
  if (BAGIAN.includes('3')) { // Ratna membagi beban: tugas Wulan yang lewat target dibantu Bayu
    await sebagai(hal, 'ratna', 'Kinerja');
    await menuLagi(hal, 'Tim', 'Beban Kerja');
    await hal.waitForSelector('.wp-bars');
    await tenang(hal);
    await catat(hal, 'BEBAN', undefined, 3000);
    await potret(hal, 'kinerja-kerja/07-beban', { tanda: [[kartu(hal, 'Pemakaian kapasitas'), 'dalam'], [kartu(hal, 'Masih longgar'), 'dalam']] });
    await kartu(hal, 'Beban dibanding kapasitas').getByRole('button', { name: 'Wulan' }).click();
    await hal.locator('.wp-table button', { hasText: 'Hitung stok AC' }).first().click();
    await hal.getByRole('button', { name: 'Alihkan / Delegasikan' }).click();
    await hal.waitForSelector('.modal');
    await pilih(hal, 'user_id', 'Bayu');
    await isiJendela(hal, 'reason', 'Wulan menyiapkan laporan akhir tahun');
    await catat(hal, 'ALIH', '.modal');
    await potret(hal, 'kinerja-kerja/08-delegasi', { tanda: [[jendela(hal).locator('div[name=mode]'), 'dalam'], [jendela(hal).locator('div[name=user_id]'), 'dalam'], [jendela(hal).getByRole('button', { name: 'Terapkan' }), 'bawah']] });
    await tekanJendela(hal, 'Terapkan');
    await catat(hal, 'ALIH-SETELAH', undefined, 2500);
    await pastikan(hal, hal_, ['Bayu Santoso', 'Wulan Handayani']);
  }
  if (BAGIAN.includes('4')) { // Aturan main: target waktu tiket dan bobot nilai
    await sebagai(hal, 'ratna', 'Kinerja');
    await menuLagi(hal, 'Konfigurasi', 'Kebijakan SLA');
    await catat(hal, 'KEBIJAKAN');
    await bukaBaris(hal, 'Tiket Bantuan');
    await tombol(hal, 'Buat Versi Baru').click();
    await tenang(hal);
    await isiKolom(hal, 'resolution_hours', '32:00');
    await isiKolom(hal, 'note', 'Kunjungan ke klinik harus dijadwalkan dulu');
    await simpanForm(hal);
    await tenang(hal);
    await catat(hal, 'VERSI', undefined, 2500);
    await hal.evaluate(() => document.activeElement?.blur());
    await gulirKe(hal, hal.locator('.o_form_view div[name=resolution_hours]').first());
    await potret(hal, 'kinerja-kerja/09-kebijakan', { tanda: [[hal.locator('.o_form_view div[name=resolution_hours]').first(), 'dalam'], [tombol(hal, 'Aktifkan'), 'bawah']] });
    await tombol(hal, 'Aktifkan').click();
    await hal.waitForSelector('.modal');
    await catat(hal, 'TANYA', '.modal');
    await jendela(hal).locator('.btn-primary').first().click();
    await hal.waitForSelector('.modal', { state: 'detached' });
    await tenang(hal);
    await catat(hal, 'AKTIF', undefined, 500);
    await menuLagi(hal, 'Konfigurasi', 'Profil KPI');
    await bukaBaris(hal, 'Layanan Pelanggan');
    await catat(hal, 'PROFIL');
    await tombol(hal, 'Buat Versi Baru').click();
    await tenang(hal);
    await catat(hal, 'BOBOT', undefined, 2000);
  }
  if (BAGIAN.includes('5')) { // Direktur: ringkasan, proses, lalu mengunci November
    await sebagai(hal, 'ratna', 'Kinerja');
    await menuLagi(hal, 'Organisasi', 'Ringkasan');
    await hal.waitForSelector('.wp-cards');
    await tenang(hal);
    await catat(hal, 'RINGKASAN', undefined, 2500);
    await potret(hal, 'kinerja-kerja/10-ringkasan', { tanda: [[kartu(hal, 'SLA perusahaan'), 'dalam'], [kartu(hal, 'Ringkasan hambatan'), 'dalam']] });
    await menuLagi(hal, 'Organisasi', 'Analisis Proses');
    await hal.waitForSelector('.wp-bars');
    await tenang(hal);
    await catat(hal, 'PROSES', undefined, 2000);
    await potret(hal, 'kinerja-kerja/11-proses', { tanda: [[kartu(hal, 'Ke mana waktu tiap proses habis').locator('li', { hasText: 'Pembelian' }), 'kanan']] });
    await menuLagi(hal, 'Konfigurasi', 'Periode');
    await bukaBaris(hal, 'November 2026');
    await catat(hal, 'PERIODE');
    await tombol(hal, 'Kunci Periode').click();
    await hal.waitForSelector('.modal');
    await tenang(hal);
    await jendela(hal).locator('div[name=confirmed] input').click();
    await catat(hal, 'KUNCI', '.modal');
    await potret(hal, 'kinerja-kerja/12-kunci', { tanda: [[jendela(hal).locator('div[name=confirmed]'), 'kanan'], [jendela(hal).getByRole('button', { name: 'Kunci Sekarang' }), 'bawah']] });
    await tekanJendela(hal, 'Kunci Sekarang');
    await pastikan(hal, '.o_form_view', ['Terkunci', 'Ratna Wijaya']);
    await catat(hal, 'TERKUNCI', undefined, 2500);
  }
  if (BAGIAN.includes('6')) { // Pendampingan dan penilaian
    await sebagai(hal, 'ratna', 'Kinerja');
    await menuLagi(hal, 'Tim', 'Anggota Tim');
    await hal.waitForSelector('.wp-table');
    await kartu(hal, 'Perlu pendampingan').locator('tr', { hasText: 'Fajar' }).getByRole('button', { name: 'Buat catatan' }).click();
    await hal.waitForSelector('.o_form_view');
    await tenang(hal);
    await isiKolom(hal, 'name', 'Tiket klinik selesai tepat waktu');
    await hal.locator('.o_form_view [name=note] .odoo-editor-editable').first().click();
    await hal.keyboard.type('Dua tiket terlambat karena menunggu jadwal masuk ruangan. Fajar akan meminta jadwal di hari pertama.');
    await hal.locator('.o_form_view div[name=shared] input').first().click();
    await simpanForm(hal);
    await tenang(hal);
    await catat(hal, 'CATATAN');
    await potret(hal, 'kinerja-kerja/13-pendampingan', { tanda: [[hal.locator('.o_form_view div[name=shared]').first(), 'kanan'], [tombol(hal, 'Buat Rencana Perbaikan'), 'bawah']] });
    await tombol(hal, 'Buat Rencana Perbaikan').click();
    await tenang(hal);
    await catat(hal, 'RENCANA', undefined, 2000);
    await pilihan(hal, 'kpi_metric', 'Kecepatan', hal.locator('.o_form_view'));
    await isiKolom(hal, 'kpi_target', '85');
    await tanggal(hal, hal.locator('.o_form_view'), 'deadline', '29/01/2027');
    await simpanForm(hal);
    await tenang(hal);
    await catat(hal, 'RENCANA TERSIMPAN');
    await potret(hal, 'kinerja-kerja/14-rencana', { tanda: [[hal.locator('div[name=kpi_metric]').first(), 'dalam'], [hal.locator('div[name=kpi_target]').first(), 'dalam'], [hal.locator('.o_form_view [name=deadline]').first(), 'kanan']] });
  }
  if (BAGIAN.includes('7')) { // Penilaian resmi memakai hasil November, lalu tanggapan Fajar
    await sebagai(hal, 'ratna', 'Kinerja');
    await menuLagi(hal, 'Penilaian', 'Penilaian');
    await baru(hal);
    await pilih(hal, 'employee_id', 'Fajar');
    await simpanForm(hal);
    await tombol(hal, 'Konfirmasi').click();
    await tenang(hal);
    await tab(hal, 'Kinerja');
    await tombol(hal, 'Ambil Hasil Terbaru').click();
    await tenang(hal);
    await catat(hal, 'PENILAIAN', undefined, 2500);
    await pastikan(hal, '.o_form_view .tab-pane.active', ['Kecepatan 83']);
    await hal.evaluate(() => document.activeElement?.blur());
    await potret(hal, 'kinerja-kerja/15-penilaian', { tanda: [[tombol(hal, 'Ambil Hasil Terbaru'), 'kanan'], [hal.locator('.o_form_view [name=kpi_summary]').first(), 'kanan']] });

    await sebagai(hal, 'fajar', 'Kinerja');
    await menuLagi(hal, 'Penilaian', 'Catatan Pendampingan');
    await catat(hal, 'CATATAN DI AKUN FAJAR');
    await menuLagi(hal, 'Penilaian', 'Penilaian');
    await hal.locator('.o_data_row', { hasText: 'Fajar' }).first().locator('td.o_data_cell').nth(1).click();
    await hal.waitForSelector('.o_form_view');
    await tenang(hal);
    await tombol(hal, 'Beri Tanggapan').click();
    await hal.waitForSelector('.modal');
    await jendela(hal).getByText('Sudah dibaca dan setuju', { exact: true }).click();
    await isiJendela(hal, 'comment', 'Mulai Januari jadwal kunjungan saya minta di hari pertama.');
    await catat(hal, 'TANGGAPAN', '.modal');
    await potret(hal, 'kinerja-kerja/16-tanggapan', { tanda: [[jendela(hal).locator('div[name=response]'), 'dalam'], [jendela(hal).getByRole('button', { name: 'Kirim Tanggapan' }), 'bawah']] });
    await tekanJendela(hal, 'Kirim Tanggapan');
    await tab(hal, 'Kinerja');
    await pastikan(hal, '.o_form_view', ['Sudah dibaca dan setuju']);
  }
  if (BAGIAN.includes('8')) { // Persetujuan: izinkan delegasi, lihat antrean, lalu delegasikan
    await sebagai(hal, 'ratna', 'Persetujuan');
    await menuLagi(hal, 'Konfigurasi', 'Kategori Persetujuan');
    await bukaBaris(hal, 'Pengadaan');
    await tab(hal, 'Approver');
    await hal.locator('.o_form_view div[name=allow_delegation] input').click();
    await simpanForm(hal);
    await catat(hal, 'KATEGORI');
    await sebagai(hal, 'ratna', 'Kinerja');
    await menuLagi(hal, 'Pekerjaan', 'Persetujuan');
    await hal.waitForSelector('.wp-cards');
    await tenang(hal);
    await catat(hal, 'PERSETUJUAN', undefined, 2500);
    await hal.locator('.wp-table button', { hasText: 'Pompa vakum cadangan' }).first().click();
    await hal.getByRole('button', { name: 'Buka dokumen' }).click();
    await hal.waitForSelector('.o_form_view');
    await tenang(hal);
    await catat(hal, 'DOKUMEN');
    await tombol(hal, 'Delegasikan').click();
    await hal.waitForSelector('.modal');
    await tenang(hal);
    await pilih(hal, 'user_id', 'Nina');
    await isiJendela(hal, 'reason', 'Saya di luar kota sampai Senin');
    await catat(hal, 'DELEGASI', '.modal');
    await potret(hal, 'kinerja-kerja/17-persetujuan', { tanda: [[jendela(hal).locator('div[name=user_id]'), 'dalam'], [jendela(hal).getByRole('button', { name: 'Delegasikan' }), 'bawah']] });
    await tekanJendela(hal, 'Delegasikan');
    await menuKiri(hal, 'Kinerja');
    await menuLagi(hal, 'Pekerjaan', 'Persetujuan');
    await hal.waitForSelector('.wp-cards');
    await tenang(hal);
    await catat(hal, 'SETELAH DELEGASI', undefined, 2500);
  }
});
