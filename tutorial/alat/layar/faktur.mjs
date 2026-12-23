// Studi kasus 7: Dimas membuat draf faktur, Bayu draf tagihan, lalu Maya memposting dan mencatat uang masuk. Mulai dari "terkirim".
import { alur, ciutkanSidebar, keluar, masuk, menuAtas, menuKiri, muatUlang, pastikan, potret, tenang, tombol } from './pustaka.mjs';

await alur(async (hal) => {
  await masuk(hal, 'dimas');
  await ciutkanSidebar(hal);
  await menuKiri(hal, 'Penjualan');
  await hal.locator('.o_data_row', { hasText: 'S00002' }).locator('td.o_data_cell').nth(1).click();
  await hal.waitForSelector('.o_form_view .o_data_row');
  await tenang(hal);
  await tombol(hal, 'Buat Faktur').click();
  const draf = hal.locator('.modal').getByRole('button', { name: 'Buat Draft' });
  await draf.waitFor();
  await tenang(hal);
  await potret(hal, 'faktur/01-buat', { tanda: [[draf, 'bawah']] });
  await draf.click();
  await hal.waitForSelector('.modal', { state: 'detached', timeout: 20000 });
  await tenang(hal);
  await keluar(hal);

  await masuk(hal, 'bayu');
  await menuKiri(hal, 'Pembelian');
  await menuAtas(hal, 'Order', 'Order Pembelian');
  for (const n of ['P00001', 'P00002']) await hal.locator('.o_data_row', { hasText: n }).locator('.o_list_record_selector input').check();
  await tenang(hal);
  const tagih = hal.getByRole('button', { name: 'Buat Tagihan', exact: true }).first();
  await potret(hal, 'faktur/06-pilih-order', { tanda: [[hal.locator('.o_data_row .o_list_record_selector').first(), 'kanan'], [tagih, 'bawah']] });
  await tagih.click();
  await tagih.waitFor({ state: 'detached', timeout: 20000 });
  await tenang(hal);
  await keluar(hal);

  await masuk(hal, 'maya');
  await menuKiri(hal, 'Keuangan & Akuntansi');
  await menuAtas(hal, 'Pelanggan', 'Faktur');
  await hal.locator('.o_data_row', { hasText: 'Klinik Sehat' }).locator('td.o_data_cell').nth(1).click();
  await hal.waitForSelector('.o_form_view .o_data_row');
  await tenang(hal);
  await potret(hal, 'faktur/02-draf', { tanda: [[tombol(hal, 'Konfirmasi'), 'bawah']] });
  await tombol(hal, 'Konfirmasi').click();
  await tombol(hal, 'Bayar').waitFor({ timeout: 30000 });
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', ['INV/2026/00001', '45.232.500,00']);
  await potret(hal, 'faktur/03-terekam', { tanda: [[tombol(hal, 'Kirim'), 'bawah'], [tombol(hal, 'Bayar'), 'bawah'], ['.o_statusbar_status']] });
  await tombol(hal, 'Bayar').click();
  const bayar = hal.locator('.modal').getByRole('button', { name: 'Buat Pembayaran' });
  await bayar.waitFor();
  await tenang(hal);
  await potret(hal, 'faktur/04-bayar', { tanda: [[hal.locator('.modal [name=journal_id]').first(), 'atas'], [bayar, 'bawah']] });
  await bayar.click();
  await hal.waitForSelector('.modal', { state: 'detached', timeout: 30000 });
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', 'Lunas');
  await potret(hal, 'faktur/05-lunas', {});

  for (const [vendor, referensi, total, gambar] of [
    ['Dingin Makmur', 'DMD-0412', '14.208.000,00', true],
    ['Komponen Udara', 'KUP-0877', '14.985.000,00', false],
  ]) {
    await menuAtas(hal, 'Vendor', 'Tagihan');
    await hal.locator('.o_data_row', { hasText: vendor }).locator('td.o_data_cell').nth(1).click();
    await hal.waitForSelector('.o_form_view .o_data_row');
    await tenang(hal);
    await hal.locator('[name=ref] input').first().fill(referensi);
    await hal.locator('[name=invoice_date] input, [name=invoice_date] button').first().click();
    await hal.locator('.o_datetime_picker .o_today').first().click();
    await hal.keyboard.press('Escape');
    await tenang(hal);
    if (gambar) await potret(hal, 'faktur/07-tagihan', { tanda: [[hal.locator('[name=ref]').first()], [hal.locator('[name=invoice_date]').first()], [tombol(hal, 'Konfirmasi'), 'bawah']] });
    await tombol(hal, 'Konfirmasi').click();
    await tombol(hal, 'Bayar').waitFor({ timeout: 30000 });
    await muatUlang(hal);
    await pastikan(hal, '.o_form_view', total);
    if (gambar) await potret(hal, 'faktur/08-tagihan-terekam', { tanda: [[tombol(hal, 'Bayar'), 'bawah'], ['.o_statusbar_status']] });
  }
});
