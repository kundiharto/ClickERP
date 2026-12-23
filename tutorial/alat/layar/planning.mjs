// Bab Jadwal shift: Ratna menjadwalkan minggu 4 Januari 2027 lalu menerbitkannya. Titik awal: awal.
import { alur, baru, menuAtas, menuKiri, pastikan, pilih, potret, simpanForm, tenang } from './pustaka.mjs';
import { catat, formulir, jendela, klikTombol, sebagai, tanggal, tulis } from './bantu-kantor.mjs';

const minggu = async (hal) => {
  for (let i = 0; i < 60 && !(await hal.locator('.o_cp_grid_bar').innerText()).includes('Sen 4/1'); i++) {
    await hal.locator('.o_cp_grid_bar button', { has: hal.locator('[data-icon=chevron_right]') }).click();
    await tenang(hal);
  }
};
// Halaman kadang tergeser ke kiri setelah menu dibuka; kembalikan dulu supaya gambar utuh.
const lurus = (hal) => hal.evaluate(() => { for (const e of document.querySelectorAll('*')) if (e.scrollLeft) e.scrollLeft = 0; });
await alur(async (hal) => {
  await sebagai(hal, 'ratna');
  await menuKiri(hal, 'Planning');
  await minggu(hal);
  await hal.locator('.o_cp_grid_table tbody tr', { hasText: 'Fajar' }).locator('td').nth(1).dblclick();
  await tenang(hal);
  await pilih(hal, 'role_id', 'Teknisi');
  await pilih(hal, 'template_id', '07:00');
  await hal.locator('div[name=repeat] input').first().click();
  await tenang(hal);
  console.log('isian', (await formulir(hal).locator('[name]').evaluateAll((e) => [...new Set(e.map((x) => x.getAttribute('name')))])).join(','));
  await catat(hal, 'ULANG', '.o_form_view', 900);
  await hal.locator('div[name=repeat] input').first().click();
  await simpanForm(hal);
  await lurus(hal);
  await potret(hal, 'planning/01-shift', { tanda: [[hal.locator('div[name=resource_id]').first(), 'dalam'], [hal.locator('div[name=role_id]').first(), 'dalam'], [hal.locator('div[name=template_id]').first(), 'dalam'], [hal.locator('div[name=repeat]').first(), 'kanan']] });
  await menuAtas(hal, 'Jadwal', 'Semua Shift');
  await hal.locator('.o_switch_view.o_list').click();
  await tenang(hal);
  await baru(hal);
  await pilih(hal, 'role_id', 'Staf Umum');
  await tanggal(hal, formulir(hal), 'start_datetime', '05/01/2027 08:00:00');
  await tanggal(hal, formulir(hal), 'end_datetime', '05/01/2027 16:00:00');
  await tulis(hal, 'name', 'Hitung stok gudang');
  await simpanForm(hal);
  await lurus(hal);
  await potret(hal, 'planning/02-terbuka', { tanda: [[hal.getByRole('button', { name: 'Rencana Otomatis' }).first(), 'bawah'], [hal.locator('div[name=resource_id]').first(), 'dalam']] });
  await klikTombol(hal, 'Rencana Otomatis');
  await catat(hal, 'OTOMATIS', '.o_form_view', 500);
  await menuAtas(hal, 'Jadwal', 'Jadwal per Sumber Daya');
  await minggu(hal);
  await catat(hal, 'GRID', '.o_cp_grid', 700);
  await lurus(hal);
  await potret(hal, 'planning/03-jadwal', { tanda: [[hal.getByRole('button', { name: 'Terbitkan & Kirim' }).first(), 'bawah']] });
  await hal.locator('.o_cp_grid_bar').getByRole('button', { name: 'Terbitkan & Kirim' }).click();
  await tenang(hal);
  await tanggal(hal, jendela(hal), 'date_from', '04/01/2027');
  await jendela(hal).locator('.modal-title').click();
  await tenang(hal);
  await tanggal(hal, jendela(hal), 'date_to', '10/01/2027');
  await jendela(hal).locator('.modal-title').click();
  await tenang(hal);
  await catat(hal, 'KIRIM', '.modal', 600);
  await lurus(hal);
  await potret(hal, 'planning/04-terbitkan', { tanda: [] });
  await jendela(hal).locator('footer button.btn-primary').first().click();
  await tenang(hal);
  await catat(hal, 'SETELAH', 'body', 500);
  await sebagai(hal, 'fajar');
  await menuKiri(hal, 'Planning');
  await minggu(hal);
  await catat(hal, 'JADWAL FAJAR', '.o_cp_grid', 700);
});
