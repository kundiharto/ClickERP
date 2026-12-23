// Studi kasus 5: Ratna menyiapkan daftar bahan dan titik mutu, Agus merakit 10 unit. Mulai dari titik simpan "diterima".
import { alur, baru, ciutkanSidebar, isiBaris, keluar, masuk, menuAtas, menuKiri, muatUlang, pastikan, pilih, potret, simpanForm, tenang, tombol } from './pustaka.mjs';

await alur(async (hal) => {
  const mulai = process.env.LANJUT ?? 'bom'; // LANJUT=mutu|rakit melewati bagian yang sudah tersimpan
  if (mulai !== 'rakit') {
    await masuk(hal, 'ratna');
    await ciutkanSidebar(hal);
  }
  if (mulai === 'bom') {
    await menuKiri(hal, 'Manufaktur');
    await menuAtas(hal, 'Produk', 'Daftar Kebutuhan Material (BOM)');
    await baru(hal);
    await pilih(hal, 'product_tmpl_id', 'SK-200', 'Pembersih Udara');
    await isiBaris(hal, 'Tambahkan baris', [['Rangka', 1], ['Kipas', 1], ['Filter HEPA', 1], ['Panel Kontrol', 1]], 'product_qty');
    await simpanForm(hal);
    await potret(hal, 'produksi/01-bom', { tanda: [[hal.locator('div[name=product_tmpl_id]').first()], [hal.locator('.nav-tabs').getByText('Operasi'), 'atas']] });
    await hal.locator('.nav-tabs').getByText('Operasi').click();
    await tenang(hal);
    await hal.getByRole('button', { name: 'Tambah Operasi' }).click();
    await tenang(hal);
    await hal.locator('div[name=name] input, div[name=name] textarea').first().fill('Rakit SK-200');
    await pilih(hal, 'workcenter_id', 'Meja Rakit');
    await simpanForm(hal);
    await potret(hal, 'produksi/02-operasi', { tanda: [[hal.locator('div[name=workcenter_id]').first()]] });
  }
  if (mulai !== 'rakit') {
    await menuKiri(hal, 'Mutu');
    await menuAtas(hal, 'Konfigurasi', 'Titik Kontrol');
    await baru(hal);
    await hal.locator('div[name=title] input').first().fill('Uji nyala dan suara kipas');
    await pilih(hal, 'product_ids', 'SK-200', 'Pembersih Udara');
    await pilih(hal, 'operation_ids', 'Rakit');
    await simpanForm(hal);
    await potret(hal, 'produksi/03-titik-mutu', { tanda: [[hal.locator('div[name=product_ids]')], [hal.locator('div[name=operation_ids]')], [hal.locator('div[name=required]')]] });
    await keluar(hal);
  }
  await masuk(hal, 'agus');
  await ciutkanSidebar(hal);
  await menuKiri(hal, 'Manufaktur');
  await baru(hal);
  await pilih(hal, 'product_id', 'SK-200', 'Pembersih Udara');
  await hal.locator('[name=product_qty] input').first().fill('10');
  await hal.keyboard.press('Tab');
  await tenang(hal);
  await simpanForm(hal);
  await potret(hal, 'produksi/04-order', { tanda: [[hal.locator('[name=product_qty]').first()], [tombol(hal, 'Konfirmasi'), 'bawah']] });
  await tombol(hal, 'Konfirmasi').click();
  await tombol(hal, 'Konfirmasi').waitFor({ state: 'detached', timeout: 20000 });
  await muatUlang(hal);
  await potret(hal, 'produksi/05-terkonfirmasi', { tanda: [[tombol(hal, 'Mulai'), 'bawah']] });

  await tombol(hal, 'Mulai').click();
  await tombol(hal, 'Mulai').waitFor({ state: 'detached', timeout: 20000 });
  await muatUlang(hal);
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Dalam Proses');

  await menuKiri(hal, 'Mutu');
  await hal.locator('.o_data_row', { hasText: 'QC00001' }).locator('td.o_data_cell').nth(1).click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await potret(hal, 'produksi/06-periksa-mutu', { tanda: [[tombol(hal, 'Lulus'), 'bawah'], [tombol(hal, 'Gagal'), 'bawah']] });
  await tombol(hal, 'Lulus').click();
  await tenang(hal);
  await muatUlang(hal);
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Lulus');

  await menuKiri(hal, 'Manufaktur');
  await hal.locator('.o_data_row', { hasText: 'WH/MO/00001' }).locator('td.o_data_cell').nth(1).click();
  await hal.waitForSelector('.o_form_view .o_data_row');
  await tenang(hal);
  await potret(hal, 'produksi/07-dalam-proses', { tanda: [[tombol(hal, 'Selesaikan Produksi'), 'bawah']] });
  await tombol(hal, 'Selesaikan Produksi').click();
  await tombol(hal, 'Selesaikan Produksi').waitFor({ state: 'detached', timeout: 20000 });
  await muatUlang(hal);
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Selesai');
  await potret(hal, 'produksi/08-selesai', { tanda: [['.o_statusbar_status']] });
});
