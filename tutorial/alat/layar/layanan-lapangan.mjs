// Bab Layanan lapangan: aturan proyek, jadwal kunjungan, material, lalu tagihannya. Titik awal: awal.
import { alur, baru, menuAtas, menuKiri, pilih, potret, simpanForm, tenang } from './pustaka.mjs';
import { bukaBaris, catat, formulir, klikTombol, sebagai, tab, tanggal, tulis } from './bantu-kantor.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'ratna');
  await menuKiri(hal, 'Layanan Lapangan');
  await menuAtas(hal, 'Konfigurasi', 'Proyek');
  await bukaBaris(hal, 'Layanan Lapangan');
  await hal.locator('div[name=fsm_require_signature] input').first().click();
  await simpanForm(hal);
  await potret(hal, 'layanan-lapangan/01-proyek', { tanda: [[hal.locator('div[name=fsm_require_signature]').first(), 'kanan'], [hal.locator('div[name=fsm_worksheet_template_id]').first(), 'dalam'], [hal.locator('div[name=fsm_track_stock]').first(), 'kanan']] });
  await menuAtas(hal, 'Tugas');
  await baru(hal);
  await hal.locator('div[name=name] textarea, div[name=name] input').first().fill('Rawat AC ruang periksa');
  await pilih(hal, 'project_id', 'Layanan Lapangan');
  await pilih(hal, 'partner_id', 'PT Klinik Sehat', 'PT Klinik Sehat Bersama');
  const ratna = hal.locator('div[name=user_ids] .o_tag', { hasText: 'Ratna' });
  if (await ratna.count()) { await ratna.first().hover(); await ratna.first().locator('.o_delete').click(); await tenang(hal); }
  await pilih(hal, 'user_ids', 'Fajar');
  await simpanForm(hal);
  await tab(hal, 'Layanan Lapangan');
  await catat(hal, 'TAB', '.o_form_view .tab-pane.active', 700);
  await tanggal(hal, formulir(hal), 'fsm_start', '12/01/2027 09:00:00');
  await tanggal(hal, formulir(hal), 'fsm_end', '12/01/2027 11:00:00');
  await simpanForm(hal);
  await potret(hal, 'layanan-lapangan/02-jadwal', { tanda: [[hal.locator('[name=fsm_start]').first(), 'dalam'], [hal.locator('[name=fsm_end]').first(), 'dalam'], [hal.getByRole('button', { name: 'Jadwalkan di Planning' }).first(), 'bawah']] });
  await klikTombol(hal, 'Jadwalkan di Planning');
  await catat(hal, 'PLANNING', 'body', 600);
  await menuKiri(hal, 'Layanan Lapangan');
  await bukaBaris(hal, 'Rawat AC');
  await tab(hal, 'Layanan Lapangan');
  const mat = hal.locator('[name=fsm_material_ids]').first();
  await mat.getByText('Tambahkan baris').click();
  await tenang(hal);
  await mat.locator('[name=product_id] input').first().fill('Perawatan');
  await tenang(hal);
  await catat(hal, 'PRODUK', '.o-autocomplete--dropdown-menu', 300);
  await hal.locator('.o-autocomplete--dropdown-menu a').first().click();
  await tenang(hal);
  await simpanForm(hal);
  await mat.evaluate((e) => e.scrollIntoView({ block: 'center' }));
  await potret(hal, 'layanan-lapangan/03-material', { tanda: [[mat.locator('.o_data_row td[name=quantity]').first(), 'bawah'], [hal.getByRole('button', { name: 'Buat Pesanan/Faktur' }).first(), 'bawah']] });
  await klikTombol(hal, 'Buat Pesanan/Faktur');
  await hal.locator('div[name=order_line]').first().waitFor();
  await tenang(hal);
  await catat(hal, 'PESANAN', '.o_action_manager', 900);
  await potret(hal, 'layanan-lapangan/04-pesanan', {});
  await menuKiri(hal, 'Planning');
  for (let i = 0; i < 60 && !(await hal.locator('.o_cp_grid_bar').innerText()).includes('Sen 11/1'); i++) { await hal.locator('.o_cp_grid_bar button', { has: hal.locator('[data-icon=chevron_right]') }).click(); await tenang(hal); }
  await catat(hal, 'PLANNING', '.o_cp_grid', 500);
});
