// Bab aplikasi/laporan-dan-tutup-buku: Maya menelusuri angka dari Neraca Saldo, Ratna menutup tahun buku 2026. Mulai dari "awal".
import { alur, baru, pastikan, potret, simpanForm, tombol } from './pustaka.mjs';
import { gulirKe, menuLagi, sebagai, tekan, tenang } from './bantu-app.mjs';

const isiTanggal = async (hal, kolom, nilai) => {
  await hal.locator(`[name=${kolom}] input, [name=${kolom}] button`).first().click();
  await hal.locator(`[name=${kolom}] input`).first().fill(nilai);
  await hal.keyboard.press('Enter');
  await tenang(hal);
};

await alur(async (hal) => {
  await sebagai(hal, 'maya', 'Keuangan & Akuntansi');
  await menuLagi(hal, 'Laporan', 'Neraca Saldo');
  await potret(hal, 'laporan-app/01-neraca-saldo', { tanda: [[hal.locator('.o_action_manager select').first(), 'bawah'], [hal.getByRole('button', { name: 'Ekspor XLSX' }), 'bawah']] });
  await menuLagi(hal, 'Laporan', 'Buku Besar');
  const bank = hal.locator('.o_action_manager tbody tr', { hasText: 'Penjualan' }).first();
  await bank.locator('td').first().click();
  await tenang(hal);
  await potret(hal, 'laporan-app/02-buku-besar', { tanda: [[bank.locator('td').first(), 'kanan']] });

  await sebagai(hal, 'ratna', 'Keuangan & Akuntansi');
  await menuLagi(hal, 'Tinjauan', 'Penutupan Tahunan');
  await baru(hal);
  await isiTanggal(hal, 'date_from', '01/01/2026');
  await isiTanggal(hal, 'date_to', '31/12/2026');
  await simpanForm(hal);
  await tekan(hal, 'Tinjau');
  await pastikan(hal, '.o_form_view', ['Laba/Rugi Tahun Berjalan 14.450.000,00', 'Alokasi Laba Ditahan']);
  await gulirKe(hal, hal.locator('.o_data_row').nth(5));
  await potret(hal, 'laporan-app/03-pemeriksaan', { tanda: [[hal.locator('.o_data_row .badge').first(), 'kanan'], [tombol(hal, 'Validasi'), 'atas']] });
  await tekan(hal, 'Validasi');
  await tekan(hal, 'Tandai sebagai Diajukan');
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Diajukan');
  await pastikan(hal, '.o_form_view', 'Tahun buku dikunci sampai');
  await potret(hal, 'laporan-app/04-diajukan', { tanda: [['.o_statusbar_status']] });
});
