// Pembantu skrip gambar bab SDM, layanan, kantor, dan administrasi.
import { ciutkanSidebar, keluar, masuk, tenang } from './pustaka.mjs';

/** Masuk sebagai seseorang. Jendela galat sisa pemulihan database ditutup dulu. */
export async function sebagai(hal, siapa) {
  await keluar(hal);
  await masuk(hal, siapa);
  if (await hal.locator('.modal').count()) { console.log('modal awal:', (await hal.locator('.modal').innerText()).replace(/\s+/g, ' ')); await hal.reload(); await tenang(hal); }
  await hal.getByRole('button', { name: 'Ciutkan menu' }).waitFor({ timeout: 5000 }).catch(() => {});
  await ciutkanSidebar(hal);
}
export const jendela = (hal) => hal.locator('.modal').last();
export const formulir = (hal) => hal.locator('.o_form_view').last();
/** Isian tanggal tampil sebagai tombol sampai diklik. */
export async function tanggal(hal, wadah, kolom, nilai) {
  const f = wadah.locator(`[name=${kolom}]`).first();
  await f.locator('button, input').first().click();
  await f.locator('input').first().fill(nilai);
  await hal.keyboard.press('Enter');
  await tenang(hal);
}
export async function tulis(hal, kolom, nilai, wadah = hal.locator('body')) {
  await wadah.locator(`div[name=${kolom}] input, div[name=${kolom}] textarea`).first().fill(String(nilai));
  await hal.keyboard.press('Tab');
  await tenang(hal);
}
export async function tab(hal, nama) { await hal.getByRole('tab', { name: nama, exact: true }).first().click(); await tenang(hal); }
export async function bukaBaris(hal, teks) {
  await hal.locator('.o_kanban_record:not(.o_kanban_ghost), .o_data_row').filter({ hasText: teks }).first().locator('td.o_data_cell').first().or(hal.locator('.o_kanban_record:not(.o_kanban_ghost)').filter({ hasText: teks }).first()).first().click();
  await tenang(hal);
}
export async function klikTombol(hal, nama, wadah = hal.locator('body')) { await wadah.getByRole('button', { name: nama, exact: true }).first().click(); await tenang(hal); }
export const catat = async (hal, judul, pemilih, n = 900) => console.log(judul, (await hal.locator(pemilih).last().innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, n));
/** Hapus semua saringan bawaan di kotak cari. */
export async function hapusSaringan(hal) {
  for (let i = 0; i < 6 && await hal.locator('.o_searchview .o_facet_remove').count(); i++) { await hal.locator('.o_searchview .o_facet_remove').first().click(); await tenang(hal); }
}
/** Isian rentang (dua tanggal dalam satu isian). ada = teks tanggal akhir yang harus tampil. */
export async function rentang(hal, wadah, kolom, dari, sampai, ada) {
  const f = wadah.locator(`[name=${kolom}]`).first();
  const semua = f.locator('button, input');
  await semua.first().click();
  await tenang(hal);
  await f.locator('input').first().fill(dari);
  await hal.keyboard.press('Enter');
  await tenang(hal);
  for (let i = 0; i < 4; i++) {
    await semua.last().click();
    await tenang(hal);
    await f.locator('input').last().fill(sampai);
    await hal.keyboard.press('Enter');
    await tenang(hal);
    const isi = await f.evaluate((e) => [...e.querySelectorAll('button, input')].map((x) => x.value || x.innerText).join(' | '));
    if (isi.includes(ada) || isi.includes(sampai)) return;
    console.log('ulangi rentang:', isi);
  }
  throw new Error(`Rentang ${kolom} tidak terisi`);
}
