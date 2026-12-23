// Bab "Studio komunikasi pemasaran": dari permintaan brosur sampai katalog dirilis. Mulai dari "awal".
import { alur, menuKiri, muatUlang, pastikan, simpanForm, tenang } from './pustaka.mjs';
import { bukaBaris, foto, gulirKe, kancing, menuLagi, sebagai, sepi, tab, tekan } from './bantu-jual.mjs';

await alur(async (hal) => {
  const f = hal.locator('.o_form_view'), jendela = hal.locator('.modal').first();
  const ya = async () => {
    await jendela.getByRole('button', { name: 'Ok', exact: true }).click();
    await hal.waitForSelector('.modal', { state: 'detached' });
    await sepi(hal);
    await tenang(hal);
  };
  const papan = async (siapa) => {
    if (siapa) await sebagai(hal, siapa, 'Produk Intelijen', 'Kreatif', 'Papan Permintaan Kreatif');
    else { await menuKiri(hal, 'Produk Intelijen'); await menuLagi(hal, 'Kreatif', 'Papan Permintaan Kreatif'); }
  };
  const bukaKartu = async () => {
    await hal.locator('.o_kanban_record').filter({ hasText: 'Brosur AC untuk pameran' }).first().click();
    await hal.waitForSelector('.o_form_view');
    await tenang(hal);
  };
  // 1. Permintaan dari pesan
  await papan('dimas');
  await menuLagi(hal, 'Kreatif', 'Tempel Permintaan (WA/Email)');
  await jendela.locator('textarea').first().fill('Tolong buatkan brosur AC Split 1 PK untuk pameran, tenggat 15/01/2027, urgent');
  await kancing(hal, 'Baca Teks', '.modal').click();
  await kancing(hal, 'Buat Permintaan', '.modal').waitFor();
  await sepi(hal);
  await tenang(hal);
  await jendela.locator("[name=title] input").first().fill('Brosur AC untuk pameran');
  await hal.keyboard.press('Tab');
  await pastikan(hal, '.modal', ['[AC-1PK] AC Split 1 PK', '15 Jan 2027', 'Tinggi']);
  const isi = await jendela.locator('.modal-body').boundingBox();
  await foto(hal, 'studio-kreatif/01-tempel', { potong: { x: isi.x, y: isi.y, width: isi.width, height: Math.min(isi.height + 60, 795 - isi.y) }, tanda: [[jendela.locator('[name=type]').first(), 'dalam'], [kancing(hal, 'Buat Permintaan', '.modal'), 'atas']] });
  await kancing(hal, 'Buat Permintaan', '.modal').click();
  await hal.waitForSelector('.o_form_view');
  await sepi(hal);
  await tenang(hal);
  // 2. Brief
  await tekan(hal, 'Buka Brief');
  await f.locator('[name=audience] textarea').fill('Pengelola klinik dan toko');
  await f.locator('[name=key_message] textarea').fill('AC hemat listrik, dipasang oleh teknisi kami');
  await simpanForm(hal);
  await gulirKe(hal, f.locator('[name=audience]').first());
  await foto(hal, 'studio-kreatif/02-brief', { tanda: [[f.locator('[name=audience]').first(), 'kanan'], [f.locator('[name=key_message]').first(), 'kanan'], [kancing(hal, 'Brief Siap'), 'bawah']] });
  await tekan(hal, 'Brief Siap');
  await ya();
  await papan();
  await bukaKartu();
  await tekan(hal, 'Mulai Produksi');
  await ya();
  // 3. Brosur disusun dari data produk
  await f.locator('.oe_stat_button').filter({ hasText: 'Katalog' }).first().click();
  await sepi(hal);
  await tenang(hal);
  await hal.locator('.o_list_button_add').first().click();
  await tenang(hal);
  await f.locator('[name=title] input, [name=title] textarea').first().fill('Brosur AC Pameran 2027');
  await simpanForm(hal);
  await tekan(hal, 'Susun');
  await ya();
  await tab(hal, 'Isi Katalog');
  await pastikan(hal, '.o_form_view', ['Tersusun', '[AC-1PK] AC Split 1 PK']);
  await foto(hal, 'studio-kreatif/03-susun', { tanda: [[f.locator('.o_data_row').first(), 'bawah'], [kancing(hal, 'Buat PDF sebagai Aset'), 'bawah']] });
  await tekan(hal, 'Buat PDF sebagai Aset');
  await jendela.getByRole('button', { name: 'Ok', exact: true }).click();
  await f.getByText('PI-').first().waitFor({ timeout: 2000 }).catch(() => {});
  await sepi(hal);
  await tenang(hal);
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k1.png` });
  await papan();
  await bukaKartu();
  await tekan(hal, 'Kirim ke Review');
  if (await jendela.isVisible()) await ya();
  // 4. Ratna memutuskan
  await sebagai(hal, 'ratna', 'Persetujuan', 'Manajer', 'Persetujuan untuk Ditinjau');
  await hal.locator('.o_kanban_record:not(.o_kanban_ghost), .o_data_row').filter({ hasText: 'Persetujuan kreatif' }).first().click();
  await tenang(hal);
  await tekan(hal, 'Setujui');
  await papan('dimas');
  await bukaKartu();
  await gulirKe(hal, f.locator('.nav-tabs').first());
  await pastikan(hal, '.o_form_view', ['KT-2026-0001.pdf', 'Disetujui']);
  await foto(hal, 'studio-kreatif/04-setuju', { tanda: [[f.locator('.o_data_row').first(), 'dalam'], [kancing(hal, 'Serahkan Hasil'), 'bawah']] });
  await tekan(hal, 'Serahkan Hasil');
  if (await jendela.isVisible()) await ya();
  await muatUlang(hal);
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k2.png` });
  await sebagai(hal, 'ratna', 'Produk Intelijen', 'Kreatif', 'Katalog & Brosur');
  await bukaBaris(hal, 'Brosur AC Pameran 2027');
  await tekan(hal, 'Rilis');
  if (await jendela.isVisible()) await ya();
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', ['Dirilis Oleh Ratna']);
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k3.png` });
});
