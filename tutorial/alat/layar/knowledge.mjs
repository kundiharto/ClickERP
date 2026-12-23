// Bab "Knowledge": Ratna menulis petunjuk kerja, mengatur siapa yang boleh mengubah, lalu Fajar mencarinya. Mulai dari "awal".
import { alur, pastikan, simpanForm, tenang } from './pustaka.mjs';
import { foto, isiKolom, kancing, menuLagi, sebagai, sepi, tab, tekan } from './bantu-jual.mjs';

await alur(async (hal) => {
  const f = hal.locator('.o_form_view'), editor = f.locator('[name=body] .odoo-editor-editable').first();
  await sebagai(hal, 'ratna', 'Knowledge');
  console.log('AWAL', (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 700));
  await hal.locator('.o_list_button_add, .o-kanban-button-new').first().click();
  await hal.waitForSelector('.o_form_view'); await tenang(hal);
  await isiKolom(hal, 'name', 'Petunjuk pemasangan AC');
  await editor.click();
  for (const baris of ['Sebelum berangkat', 'Cek pompa vakum, kunci pas, dan pipa cadangan.', 'Hubungi pelanggan 30 menit sebelum tiba.', 'Setelah terpasang', 'Nyalakan AC 15 menit dan ukur suhu ruangan.', 'Minta tanda tangan pelanggan di lembar kerja.']) {
    await hal.keyboard.type(baris);
    await hal.keyboard.press('Enter');
  }
  await simpanForm(hal);
  await foto(hal, 'knowledge/01-artikel', { tanda: [[f.locator('[name=name]').first(), 'dalam'], [editor, 'dalam'], [kancing(hal, 'Artikel Anak Baru'), 'bawah']] });
  await tekan(hal, 'Simpan Versi');
  await tab(hal, 'Berbagi');
  const izin = f.locator('[name=internal_permission]').first();
  await izin.scrollIntoViewIfNeeded();
  if (await izin.locator('select').count()) await izin.locator('select').selectOption({ label: 'Bisa Membaca' });
  else { await izin.locator('input').first().click(); await hal.locator('.o_select_menu_item').filter({ hasText: 'Bisa Membaca' }).first().click(); }
  await simpanForm(hal);
  console.log('BERBAGI', (await f.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1200), await f.locator('[name=internal_permission]').first().innerHTML().then((h) => h.slice(0, 600)));
  await foto(hal, 'knowledge/02-berbagi', { tanda: [[f.locator('[name=internal_permission]').first(), 'kanan'], [f.locator('[name=share_to_web]').first(), 'kanan']] });
  await menuLagi(hal, 'Templat');
  console.log('TEMPLAT', (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  await foto(hal, 'knowledge/03-templat');

  await sebagai(hal, 'fajar', 'Knowledge');
  await hal.locator('.o_searchview_input').fill('pompa vakum');
  await hal.keyboard.press('Enter');
  await sepi(hal); await tenang(hal);
  await pastikan(hal, '.o_action_manager', ['Petunjuk pemasangan AC']);
  await foto(hal, 'knowledge/04-cari', { tanda: [[hal.locator('.o_searchview').first(), 'kanan']] });
  await hal.locator('.o_kanban_record:not(.o_kanban_ghost), .o_data_row').filter({ hasText: 'Petunjuk pemasangan AC' }).first().click();
  await hal.waitForSelector('.o_form_view'); await tenang(hal);
  console.log('FAJAR', (await f.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
});
