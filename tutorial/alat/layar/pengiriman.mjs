// Studi kasus 6: Wulan mengirim barang ke klinik. Mulai dari titik simpan "dirakit".
import { alur, ciutkanSidebar, masuk, menuKiri, muatUlang, pastikan, potret, tenang, tombol } from './pustaka.mjs';

await alur(async (hal) => {
  await masuk(hal, 'wulan');
  await ciutkanSidebar(hal);
  await menuKiri(hal, 'Inventaris');
  const kirim = hal.getByRole('button', { name: /Untuk Dikirim|Untuk Pengiriman/ }).first();
  await potret(hal, 'pengiriman/01-inventaris', { tanda: [[kirim, 'kanan']] });
  await kirim.click();
  await tenang(hal);
  await hal.locator('.o_data_row', { hasText: 'S00002' }).locator('td.o_data_cell').nth(1).click();
  await hal.waitForSelector('.o_form_view .o_data_row');
  await tenang(hal);
  await potret(hal, 'pengiriman/02-siap', { tanda: [[hal.locator('.o_field_x2many .o_data_row [name=quantity]').first(), 'kanan'], [tombol(hal, 'Validasi'), 'bawah']] });
  await tombol(hal, 'Validasi').click();
  // Jendela ini hanya muncul pada pengiriman pertama. SMS dimatikan supaya tidak ada pesan nyata yang terkirim.
  const tanpaSms = hal.locator('.modal').getByRole('button', { name: 'Nonaktifkan SMS' });
  await tanpaSms.waitFor({ timeout: 15000 });
  await potret(hal, 'pengiriman/03-sms', { tanda: [[tanpaSms, 'bawah']] });
  await tanpaSms.click();
  await tombol(hal, 'Validasi').waitFor({ state: 'detached', timeout: 20000 });
  await muatUlang(hal);
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Selesai');
  await potret(hal, 'pengiriman/04-selesai', { tanda: [['.o_statusbar_status']] });
});
