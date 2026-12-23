// Fungsi tambahan untuk skrip bab aplikasi (pembelian sampai keuangan). Dasarnya tetap pustaka.mjs.
import { baru, ciutkanSidebar, keluar, masuk, menuKiri, muatUlang, pastikan, pilih, simpanForm, tenang as diam, tombol } from './pustaka.mjs';

/** Seperti tenang(), tetapi lebih sabar bila server sedang sibuk. */
export async function tenang(hal) {
  await diam(hal);
  await hal.waitForFunction(() => !document.querySelector('.o_loading_indicator, .o_blockUI'), null, { timeout: 90000 });
  await hal.waitForTimeout(150);
}

/** Masuk sebagai seseorang, lalu buka satu aplikasi. */
export async function sebagai(hal, siapa, aplikasi) {
  hal.setDefaultTimeout(60000);
  await keluar(hal);
  await masuk(hal, siapa);
  await ciut(hal);
  if (!aplikasi) return;
  await menuKiri(hal, aplikasi);
  await ciut(hal);
}
/** Tombol ciut baru bereaksi setelah layar pertama selesai dimuat, jadi dicoba sampai bilahnya benar-benar sempit. */
async function ciut(hal) {
  for (let i = 0; i < 10 && !(await hal.getByRole('button', { name: 'Lebarkan menu' }).isVisible()); i++) {
    await ciutkanSidebar(hal);
    await hal.waitForTimeout(400);
  }
}
/** Buka baris daftar yang memuat teks tertentu. */
export async function bukaBaris(hal, teks) {
  await hal.locator('.o_list_view .o_data_row', { hasText: teks }).first().locator('td.o_data_cell:not(.o_boolean_favorite_cell):not(.o_priority_cell)').nth(1).click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
}
/** Klik tombol formulir, tunggu, lalu muat ulang supaya kotak panduan ikut berganti. */
export async function tekan(hal, nama, { ulang = true } = {}) {
  await tombol(hal, nama).click();
  await tenang(hal);
  if (ulang) await muatUlang(hal);
}
export const diModal = (hal, nama) => hal.locator('.modal').getByRole('button', { name: nama, exact: true }).first();
export async function tekanModal(hal, nama) {
  await diModal(hal, nama).click();
  await hal.waitForSelector('.modal', { state: 'detached', timeout: 90000 });
  await tenang(hal);
}
export const status = (hal, teks) => pastikan(hal, '.o_statusbar_status [aria-checked=true]', teks);
/** Isi satu isian formulir biasa (teks atau angka). */
export async function isiKolom(hal, kolom, nilai, wadah = '') {
  await hal.locator(`${wadah} [name=${kolom}] input, ${wadah} [name=${kolom}] textarea`).first().fill(String(nilai));
  await hal.keyboard.press('Tab');
  await tenang(hal);
}
/** Ubah angka di satu sel baris formulir. */
export async function isiSel(hal, barisKe, kolom, nilai) {
  const sel = hal.locator('.o_field_x2many .o_data_row').nth(barisKe).locator(`td[name=${kolom}]`);
  await sel.click();
  await sel.locator('input').first().fill(String(nilai));
  await hal.keyboard.press('Tab');
  await tenang(hal);
}
export async function tab(hal, nama) {
  await hal.locator('.o_form_view .nav-tabs').getByText(nama, { exact: true }).first().click();
  await tenang(hal);
}
export async function gulirKe(hal, loc) {
  await loc.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await hal.waitForTimeout(400);
}
/** Menu bilah atas, termasuk yang tersembunyi di balik tombol + pada layar sempit. */
export async function menuLagi(hal, induk, anak) {
  const biasa = hal.locator('.o_menu_sections > *:visible').getByText(induk, { exact: true }).first();
  if (await biasa.isVisible()) await biasa.click();
  else await hal.locator('.o_menu_sections_more').click();
  await hal.locator('.o-dropdown--menu').getByText(anak, { exact: true }).first().click();
  await tenang(hal);
}
/** Buat dan konfirmasi order produksi SK-200. */
export async function orderProduksi(hal, jumlah) {
  await baru(hal);
  await pilih(hal, 'product_id', 'SK-200', 'Pembersih Udara');
  await isiKolom(hal, 'product_qty', jumlah);
  await simpanForm(hal);
  await tekan(hal, 'Konfirmasi');
  await status(hal, 'Dikonfirmasi');
}
