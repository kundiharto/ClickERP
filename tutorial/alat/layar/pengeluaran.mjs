// Bab aplikasi/pengeluaran: Ratna mengajukan biaya yang ia talangi, lalu memposting dan menggantinya.
import { alur, baru, muatUlang, pastikan, pilih, potret, simpanForm, tombol } from './pustaka.mjs';
import { bukaBaris, isiKolom, menuLagi, sebagai, tekan, tenang } from './bantu-app.mjs';

const status = (hal, nama) => hal.locator('.o_search_panel_filter_value', { hasText: nama }).locator('label').first();

await alur(async (hal) => {
  await sebagai(hal, 'ratna', 'Pengeluaran');
  await baru(hal);
  await isiKolom(hal, 'name', 'Bensin antar barang ke Cimahi');
  await pilih(hal, 'product_id', 'Travel', 'Travel');
  await isiKolom(hal, 'total_amount_currency', '185000');
  await simpanForm(hal);
  await potret(hal, 'pengeluaran/01-isi', { tanda: [[hal.locator('div[name=product_id]').first(), 'kanan'], [hal.locator('div[name=total_amount_currency]').first(), 'kanan'], [tombol(hal, 'Ajukan'), 'bawah']] });
  await tekan(hal, 'Ajukan');
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Disetujui');

  // Maya (akuntan) belum bisa membuka daftarnya (cacat next_appraisal_date), jadi administrator yang memproses.
  await menuLagi(hal, 'Pengeluaran Saya', 'Pengeluaran untuk Diproses');
  await status(hal, 'Diajukan').click();
  await tenang(hal);
  await status(hal, 'Disetujui').click();
  await tenang(hal);
  await pastikan(hal, '.o_list_view', 'Bensin antar barang');
  await potret(hal, 'pengeluaran/02-diproses', { tanda: [[status(hal, 'Disetujui'), 'kanan'], [hal.locator('.o_data_row').first().locator('td[name=name]'), 'bawah']] });
  await bukaBaris(hal, 'Bensin');
  await hal.locator('.o-form-buttonbox button', { hasText: 'Entri Jurnal' }).first().click();
  await tenang(hal);
  await hal.waitForTimeout(1500);
  console.log('JURNAL', (await hal.locator('.o_form_view').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1200));
  await potret(hal, 'pengeluaran/03-jurnal', { tanda: [[tombol(hal, 'Konfirmasi'), 'bawah']] });
  await tekan(hal, 'Konfirmasi');
  await tombol(hal, 'Bayar').click();
  await hal.waitForSelector('.modal');
  await tenang(hal);
  console.log('BAYAR', (await hal.locator('.modal').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  await potret(hal, 'pengeluaran/04-bayar', { tanda: [[hal.locator('.modal [name=amount]').first(), 'kanan']] });
  await hal.locator('.modal').getByRole('button', { name: /Create Payment|Buat Pembayaran/ }).first().click();
  await hal.waitForSelector('.modal', { state: 'detached', timeout: 90000 });
  await tenang(hal);
  await menuLagi(hal, 'Pengeluaran Saya', 'Pengeluaran untuk Diproses').catch((e) => console.log('MENU', String(e).slice(0, 100)));
  await muatUlang(hal);
  console.log('AKHIR', (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 500));
});
