// Bab aplikasi/aplikasi-ai: administrator menyalakan sambungan, Dimas menyambungkan aplikasi, lalu mencabutnya. Mulai dari "aplikasi".
// Izin "Pengguna Sambungan AI" untuk Dimas diberikan lewat data/53_sambungan_ai.py.
import { alur, pastikan } from './pustaka.mjs';
import { tekan, tenang } from './bantu-app.mjs';
import { diModal, foto, isiKolom, kancing, menuLagi, sebagai } from './bantu-jual.mjs';

/** Menu tanpa anak: langsung di bilah atas, atau di balik tombol + pada layar sempit. */
const menu = async (hal, nama) => {
  await menuLagi(hal, nama);
  const lipat = hal.locator('.o-dropdown--menu').getByText(nama, { exact: true }).first();
  if (await lipat.isVisible()) { await lipat.click(); await tenang(hal); }
};

await alur(async (hal) => {
  const f = hal.locator('.o_form_view'), m = hal.locator('.modal');
  await sebagai(hal, 'admin', 'AI');
  await menu(hal, 'Pengaturan Sambungan');
  await f.locator('[name=clickerp_mcp_enabled] input').check();
  await isiKolom(hal, 'clickerp_mcp_public_url', 'http://localhost:8075');
  await foto(hal, 'aplikasi-ai/01-pengaturan', { tanda: [[f.locator('[name=clickerp_mcp_enabled]').first(), 'kanan'], [f.locator('[name=clickerp_mcp_public_url]').first(), 'kanan'], [kancing(hal, 'Simpan', '.o_action_manager'), 'bawah']] });
  await kancing(hal, 'Simpan', '.o_action_manager').click();
  await tenang(hal);

  await sebagai(hal, 'dimas', 'AI');
  await menu(hal, 'Aplikasi Tersambung');
  await kancing(hal, 'Sambungkan Aplikasi', '.o_action_manager').click();
  await m.waitFor();
  await tenang(hal);
  console.log('PILIH', (await m.innerText()).replace(/\s*\n+\s*/g, ' | '));
  await m.locator('[name=allow_propose] input').check();
  await foto(hal, 'aplikasi-ai/03-pilih', { tanda: [[m.locator('[name=app]').first(), 'kanan'], [m.locator('[name=area_sales]').first(), 'kanan'], [diModal(hal, 'Buat Sambungan'), 'bawah']] });
  await diModal(hal, 'Buat Sambungan').click();
  await diModal(hal, 'Sudah Saya Salin').waitFor();
  await tenang(hal);
  // Kunci latihan disamarkan supaya pola kunci asli tidak ikut ke situs.
  await hal.evaluate(() => {
    const jalan = document.createTreeWalker(document.querySelector('.modal'), NodeFilter.SHOW_TEXT);
    const kunci = document.querySelector('.modal [name=secret]')?.innerText.trim().split(/\s/)[0];
    while (jalan.nextNode()) if (kunci && jalan.currentNode.data.includes(kunci)) jalan.currentNode.data = jalan.currentNode.data.replaceAll(kunci, '••••••••••••••••••••');
  });
  await foto(hal, 'aplikasi-ai/04-kunci', { tanda: [[m.locator('[name=secret]').first(), 'kanan'], [m.getByText('Salin Pengaturan').first(), 'kanan'], [diModal(hal, 'Sudah Saya Salin'), 'bawah']] });
  await diModal(hal, 'Sudah Saya Salin').click();
  await m.waitFor({ state: 'detached' });
  await tenang(hal);
  console.log('SETELAH', (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  if (!(await f.isVisible())) { await hal.locator('.o_data_row td.o_data_cell, .o_kanban_record').first().click(); await hal.waitForSelector('.o_form_view'); await tenang(hal); }
  await foto(hal, 'aplikasi-ai/05-koneksi', { tanda: [[kancing(hal, 'Jeda'), 'bawah'], [kancing(hal, 'Cabut Akses'), 'bawah']] });
  await kancing(hal, 'Cabut Akses').click();
  await tenang(hal);
  if (await m.isVisible()) { console.log('CABUT', (await m.innerText()).replace(/\s*\n+\s*/g, ' | ')); await m.locator('footer button').first().click(); await tenang(hal); }
  await pastikan(hal, '.o_form_view', ['Dicabut']);
});
