// Studi kasus 6, bagian kedua: Fajar memasang AC di klinik. Mulai dari titik simpan "terkirim".
import { alur, baru, ciutkanSidebar, masuk, menuKiri, muatUlang, pastikan, pilih, potret, simpanForm, tenang, tombol } from './pustaka.mjs';

await alur(async (hal) => {
  await masuk(hal, 'fajar');
  await ciutkanSidebar(hal);
  await menuKiri(hal, 'Layanan Lapangan');
  await baru(hal);
  await hal.locator('div[name=name] textarea, div[name=name] input').first().fill('Pasang 4 AC di klinik');
  await pilih(hal, 'project_id', 'Layanan Lapangan');
  await pilih(hal, 'partner_id', 'PT Klinik Sehat', 'PT Klinik Sehat Bersama');
  await simpanForm(hal);
  const mulai = tombol(hal, 'Mulai Timer');
  await potret(hal, 'pemasangan/01-tugas', { tanda: [[hal.locator('div[name=project_id]').first(), 'kanan'], [hal.locator('div[name=partner_id]').first(), 'kanan'], [mulai, 'bawah']] });
  await mulai.click();
  await tombol(hal, 'Hentikan Timer').waitFor();
  await hal.getByRole('tab', { name: 'Layanan Lapangan' }).click();
  await tenang(hal);
  await pastikan(hal, 'div[name=fsm_address]', 'Jl. Contoh Kesehatan No. 8');

  const lembar = hal.locator('[name=fsm_worksheet_line_ids]');
  for (const [i, teks] of ['Dinding siap, listrik tersedia', 'Memasang 4 AC dan menguji suhunya', 'Selesai'].entries()) {
    const sel = lembar.locator('.o_data_row').nth(i).locator('td[name=value]');
    await sel.click();
    await sel.locator('textarea, input').first().fill(teks);
  }
  await hal.locator('div[name=fsm_signed_by] input').fill('Laras Anggraini');
  await tenang(hal);
  await lembar.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await potret(hal, 'pemasangan/02-lembar-kerja', { tanda: [[lembar.locator('.o_data_row').nth(1).locator('td[name=value]'), 'dalam'], [lembar.locator('.o_data_row').nth(2).locator('td[name=value]'), 'dalam']] });

  await hal.locator('[name=fsm_signature]').getByText(/tanda tangan/i).last().click();
  const jendela = hal.locator('.modal');
  const kanvas = await jendela.locator('canvas').boundingBox();
  const titik = [[.3, .6], [.35, .3], [.4, .65], [.45, .35], [.5, .6], [.55, .45], [.6, .55], [.7, .5]];
  await hal.mouse.move(kanvas.x + kanvas.width * titik[0][0], kanvas.y + kanvas.height * titik[0][1]);
  await hal.mouse.down();
  for (const [x, y] of titik.slice(1)) await hal.mouse.move(kanvas.x + kanvas.width * x, kanvas.y + kanvas.height * y, { steps: 8 });
  await hal.mouse.up();
  const ambil = jendela.getByRole('button', { name: 'Ambil dan Tandai' });
  await potret(hal, 'pemasangan/03-tanda-tangan', { tanda: [[ambil, 'bawah']] });
  await ambil.click();
  await jendela.waitFor({ state: 'hidden' });
  await simpanForm(hal);
  await tombol(hal, 'Tandai Selesai').click();
  await tombol(hal, 'Tandai Selesai').waitFor({ state: 'hidden' });
  await muatUlang(hal);
  await hal.getByRole('tab', { name: 'Layanan Lapangan' }).click();
  await tenang(hal);
  await potret(hal, 'pemasangan/04-selesai', { tanda: [[hal.locator('div[name=fsm_done_date]').first(), 'kanan'], [hal.locator('div[name=fsm_signed_by]').first(), 'kanan']] });
});
