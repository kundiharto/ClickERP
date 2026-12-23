// Studi kasus 7 (pajak): Maya mengisi nomor faktur pajak lalu menghitung Masa PPN. Mulai dari "difakturkan".
import { alur, baru, ciutkanSidebar, masuk, menuAtas, menuKiri, pastikan, potret, simpanForm, tenang, tombol } from './pustaka.mjs';

await alur(async (hal) => {
  await masuk(hal, 'maya');
  await ciutkanSidebar(hal);
  await menuKiri(hal, 'Keuangan & Akuntansi');
  // Nomor di bawah ini karangan untuk latihan.
  for (const [induk, menu, mitra, nomor, gambar] of [
    ['Pelanggan', 'Faktur', 'Klinik Sehat', '04002600000000001'],
    ['Vendor', 'Tagihan', 'Dingin Makmur', '04002600000000412', 'faktur/09-nomor-pajak'],
    ['Vendor', 'Tagihan', 'Komponen Udara', '04002600000000877'],
  ]) {
    await menuAtas(hal, induk, menu);
    await hal.locator('.o_data_row', { hasText: mitra }).locator('td.o_data_cell').nth(1).click();
    await hal.waitForSelector('.o_form_view .nav-tabs');
    await tenang(hal);
    await hal.locator('.nav-tabs').getByText('Pajak (Indonesia)').click();
    const isian = hal.locator('[name=clickerp_fp_number] input');
    await isian.fill(nomor);
    await simpanForm(hal);
    if (gambar) await hal.locator('.o_form_view .nav-tabs').first().evaluate((el) => el.scrollIntoView({ block: 'center' }));
    if (gambar) await potret(hal, gambar, { tanda: [[hal.locator('.nav-tabs').getByText('Pajak (Indonesia)'), 'atas'], [hal.locator('[name=clickerp_fp_number]').first()]] });
  }
  await hal.locator('.o_menu_sections_more').click();
  await hal.locator('.o-dropdown--menu').getByText('Masa PPN', { exact: true }).first().click();
  await tenang(hal);
  await baru(hal);
  await tombol(hal, 'Hitung Ulang dari Pembukuan').click();
  await hal.waitForFunction(() => /1\.589\.500,00/.test(document.querySelector('.o_form_view')?.innerText ?? ''), null, { timeout: 20000 });
  await tenang(hal);
  await pastikan(hal, '.o_form_view', ['Rp 4.482.500,00', 'Rp 2.893.000,00', 'Rp 1.589.500,00']);
  await potret(hal, 'faktur/10-masa-ppn', { tanda: [[tombol(hal, 'Hitung Ulang dari Pembukuan'), 'bawah'], [hal.locator('[name=underpaid]').first(), 'kanan']] });
});
