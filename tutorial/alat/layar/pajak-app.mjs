// Bab aplikasi/pajak: Maya memotong PPh 23 atas jasa perawatan, menerbitkan bukti potong, lalu memeriksa daftar faktur pajak. Mulai dari "awal".
import { alur, baru, isiBaris, pastikan, pilih, potret, simpanForm } from './pustaka.mjs';
import { bukaBaris, gulirKe, isiKolom, menuLagi, sebagai, tekan, tenang } from './bantu-app.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'maya', 'Keuangan & Akuntansi');
  await menuLagi(hal, 'Pajak Indonesia', 'Faktur Pajak');
  await pastikan(hal, '.o_list_view', ['Keluaran', 'Masukan', '04002600000000412']);
  const sel = (n) => hal.locator('.o_data_row').last().locator('td').nth(n);
  await potret(hal, 'pajak-app/01-faktur-pajak', { tanda: [[sel(3), 'bawah'], [sel(9), 'bawah']] });

  await menuLagi(hal, 'Vendor', 'Tagihan');
  await baru(hal);
  await pilih(hal, 'partner_id', 'Karya Teknik', 'Karya Teknik');
  await isiKolom(hal, 'ref', 'KTM-031');
  await hal.locator('[name=invoice_date] input, [name=invoice_date] button').first().click();
  await hal.locator('.o_datetime_picker .o_today').first().click();
  await hal.keyboard.press('Escape');
  await isiBaris(hal, 'Tambahkan baris', [['Perawatan', 1]], 'quantity');
  const objek = hal.locator('.o_data_row td[name=clickerp_tax_object_id]').first();
  await objek.click();
  await objek.locator('input').fill('perawatan');
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'perawatan' }).first().click();
  await tenang(hal);
  await simpanForm(hal);
  await pastikan(hal, '.o_form_view', 'Jasa perawatan/perbaikan selain konstruksi');
  await potret(hal, 'pajak-app/02-objek', { tanda: [[objek, 'bawah'], [hal.locator('.o_form_view').getByRole('button', { name: 'Konfirmasi', exact: true }), 'bawah']] });
  await tekan(hal, 'Konfirmasi');
  await pastikan(hal, '.o_form_view', ['30.000,00', 'Jumlah Belum Dibayar Rp 1.470.000,00']);
  await gulirKe(hal, hal.locator('[name=amount_residual]').last());

  await menuLagi(hal, 'Pajak Indonesia', 'Bukti Potong PPh');
  await bukaBaris(hal, 'Karya');
  await tekan(hal, 'Terbitkan');
  await pastikan(hal, '.o_form_view', ['BP/2026/12/00001', '30.000,00', '24-104-29']);
  await potret(hal, 'pajak-app/03-bukti-potong', { tanda: [[hal.locator('.o_form_view').getByRole('button', { name: 'Cetak PDF', exact: true }), 'bawah'], ['.o_statusbar_status'], [hal.locator('div[name=amount]').first(), 'kiri']] });

  await menuLagi(hal, 'Pajak Indonesia', 'Laporan PPh');
  await hal.locator('.modal').getByRole('button', { name: 'Daftar Bukti Potong (PDF)' }).waitFor();
  await tenang(hal);
  await potret(hal, 'pajak-app/04-laporan', { tanda: [[hal.locator('.modal').getByRole('button', { name: 'Daftar Bukti Potong (PDF)' }), 'atas'], [hal.locator('.modal').getByRole('button', { name: 'Ekspor XLSX' }), 'atas']] });
});
