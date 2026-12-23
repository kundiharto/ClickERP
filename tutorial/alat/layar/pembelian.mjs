// Studi kasus 4: Bayu membeli AC dan komponen, Wulan menerima barangnya. Mulai dari titik simpan "pesanan".
import { alur, ciutkanSidebar, isiBaris, keluar, masuk, menuKiri, muatUlang, pastikan, pilih, potret, simpanForm, tenang, tombol } from './pustaka.mjs';

await alur(async (hal) => {
  await masuk(hal, 'bayu');
  await menuKiri(hal, 'Pembelian');
  await ciutkanSidebar(hal);
  const beli = async (pemasok, produk) => {
    await hal.locator('.o_control_panel').getByRole('button', { name: 'Baru', exact: true }).click();
    await tenang(hal);
    await pilih(hal, 'partner_id', pemasok);
    await isiBaris(hal, 'Tambahkan produk', produk, 'product_qty');
    await simpanForm(hal);
  };
  const konfirmasi = async () => {
    await tombol(hal, 'Konfirmasi Order').click();
    await tombol(hal, 'Terima').waitFor({ timeout: 20000 });
    await muatUlang(hal);
  };
  await beli('PT Dingin Makmur', [['AC Split', 4]]);
  await pastikan(hal, '.o_form_view', ['P00001', '12.800.000,00', '1.408.000,00', '14.208.000,00']);
  await potret(hal, 'pembelian/01-ppw', { tanda: [[hal.locator('div[name=partner_id]').first()], [tombol(hal, 'Kirim PPw'), 'bawah'], [tombol(hal, 'Konfirmasi Order'), 'bawah']] });
  await konfirmasi();
  await potret(hal, 'pembelian/02-order', { tanda: [[hal.getByRole('button', { name: /Penerimaan/ }).first(), 'kanan'], [tombol(hal, 'Terima'), 'bawah'], ['.o_statusbar_status']] });

  await beli('CV Komponen Udara', [['Rangka', 10], ['Kipas', 10], ['Filter HEPA', 10], ['Panel Kontrol', 10]]);
  await pastikan(hal, '.o_form_view', ['P00002', '4.500.000', '3.500.000', '3.000.000', '2.500.000', '13.500.000,00', '1.485.000,00', '14.985.000,00']);
  await hal.locator('.o_form_view .nav-tabs').first().evaluate((el) => el.scrollIntoView());
  await hal.waitForTimeout(400);
  await potret(hal, 'pembelian/03-komponen', { tanda: [[hal.locator('[name=tax_totals]').first()]] });
  await konfirmasi();

  await keluar(hal);
  await masuk(hal, 'wulan');
  await menuKiri(hal, 'Inventaris');
  await potret(hal, 'pembelian/04-inventaris', { tanda: [[hal.getByRole('button', { name: /Untuk Diterima/ }), 'kanan']] });
  await hal.getByRole('button', { name: /Untuk Diterima/ }).click();
  await tenang(hal);
  await potret(hal, 'pembelian/05-daftar-terima', {});
  for (const [nomor, gambar] of [['P00001'], ['P00002', '06-terima']]) {
    await hal.locator('.o_data_row', { hasText: nomor }).locator('td.o_data_cell').nth(1).click();
    await hal.waitForSelector('.o_form_view .o_data_row');
    await tenang(hal);
    if (gambar) await potret(hal, `pembelian/${gambar}`, { tanda: [[hal.locator('.o_field_x2many .o_data_row [name=quantity]').first(), 'kanan'], [tombol(hal, 'Validasi'), 'bawah']] });
    await tombol(hal, 'Validasi').click();
    await tombol(hal, 'Validasi').waitFor({ state: 'detached', timeout: 20000 });
    await muatUlang(hal);
    await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Selesai');
    await hal.locator('.breadcrumb-item a, .o_back_button').last().click();
    await tenang(hal);
  }
});
