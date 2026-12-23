// Bab "Konten dan kehadiran digital": artikel ditulis, disetujui, dijadwalkan, dicatat terbit. Mulai dari "awal".
import { alur, menuKiri, muatUlang, pastikan, pilih, simpanForm, tenang } from './pustaka.mjs';
import { bukaBaris, foto, kancing, menuLagi, sebagai, sepi, tekan } from './bantu-jual.mjs';

const JUDUL = 'Cara memilih ukuran AC untuk ruang tunggu';
await alur(async (hal) => {
  const f = hal.locator('.o_form_view'), jendela = hal.locator('.modal').first();
  const baru = async () => {
    await hal.locator('.o_list_button_add, .o-kanban-button-new').first().click();
    await hal.waitForSelector('.o_form_view');
    await tenang(hal);
  };
  const ya = async () => {
    await jendela.getByRole('button', { name: 'Ok', exact: true }).click();
    await hal.waitForSelector('.modal', { state: 'detached' });
    await sepi(hal);
    await tenang(hal);
  };
  const buka = async () => {
    await hal.getByText(JUDUL).first().click();
    await hal.waitForSelector('.o_form_view');
    await tenang(hal);
  };
  await sebagai(hal, 'ratna', 'Produk Intelijen', 'Kehadiran Digital', 'Website');
  await baru();
  await f.locator('[name=name] input').first().fill('Toko Sejuk');
  await f.locator('[name=base_url] input').first().fill('https://toko.example.com');
  await simpanForm(hal);

  await sebagai(hal, 'dimas', 'Produk Intelijen', 'Konten', 'Konten');
  await baru();
  await f.locator('[name=title] input, [name=title] textarea').first().fill(JUDUL);
  await pilih(hal, 'product_ids', 'AC Split 1 PK');
  await pilih(hal, 'website_ids', 'Toko Sejuk');
  await simpanForm(hal);
  await foto(hal, 'konten/01-rencana', { tanda: [[f.locator('[name=product_ids]').first(), 'kanan'], [f.locator('[name=website_ids]').first(), 'dalam'], [kancing(hal, 'Mulai Menulis'), 'bawah']] });
  await tekan(hal, 'Mulai Menulis');
  await tekan(hal, 'Buka Isi');
  const isi = f.locator('[name=body] .odoo-editor-editable, [name=body] [contenteditable=true]').first();
  await isi.click();
  await hal.keyboard.press('Meta+a');
  await hal.keyboard.press('Backspace');
  await hal.keyboard.type('Ukur luas ruang tunggu lebih dulu. Tim kami bisa membantu menghitung ukuran AC yang pas.');
  await simpanForm(hal);
  await foto(hal, 'konten/02-tulis', { tanda: [[isi, 'dalam'], [kancing(hal, 'Ajukan'), 'kanan']] });
  await tekan(hal, 'Ajukan');
  await ya();

  await sebagai(hal, 'ratna', 'Persetujuan', 'Manajer', 'Persetujuan untuk Ditinjau');
  await hal.locator('.o_data_row, .o_kanban_record:not(.o_kanban_ghost)').filter({ hasText: 'Persetujuan publikasi' }).first().locator('td').nth(1).click();
  await tenang(hal);
  await tekan(hal, 'Setujui');

  await sebagai(hal, 'dimas', 'Produk Intelijen', 'Konten', 'Konten');
  await buka();
  await tekan(hal, 'Jadwalkan');
  await muatUlang(hal);
  await tekan(hal, 'Buka Publikasi');
  await bukaBaris(hal, 'Toko Sejuk');
  await f.locator('[name=url] input').first().fill('https://toko.example.com/cara-memilih-ac');
  await simpanForm(hal);
  await foto(hal, 'konten/03-terbit', { tanda: [[f.locator('[name=url]').first(), 'kanan'], [kancing(hal, 'Catat Terbit'), 'kanan']] });
  await tekan(hal, 'Catat Terbit');
  await ya();
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', ['Dicatat Oleh', 'Dimas']);

  await menuKiri(hal, 'Produk Intelijen');
  await menuLagi(hal, 'Kehadiran Digital', 'Tempel Daftar URL');
  await pilih(hal, 'product_id', 'AC Split 1 PK');
  await jendela.locator('textarea').first().fill('https://toko.example.com/ac-split-1-pk\nhttps://lain.example.com/ac');
  await kancing(hal, 'Baca', '.modal').click();
  await kancing(hal, 'Simpan yang Dicentang', '.modal').waitFor();
  await sepi(hal);
  await tenang(hal);
  console.log((await jendela.innerText()).replace(/\s*\n+\s*/g, ' | '));
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k1.png` });
  await tekan(hal, 'Simpan yang Dicentang', '.modal');
  if (await jendela.isVisible()) await kancing(hal, 'Tutup', '.modal').click();
  await menuKiri(hal, 'Produk Intelijen');
  await menuLagi(hal, 'Kehadiran Digital', 'Peta Kehadiran');
  await sepi(hal);
  await tenang(hal);
  console.log((await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1500));
  await pastikan(hal, '.o_action_manager', ['Toko Sejuk', 'AC Split 1 PK']);
  await foto(hal, 'konten/04-peta');
});
