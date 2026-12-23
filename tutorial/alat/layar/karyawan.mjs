// Bab Karyawan dan keterampilan: melengkapi data Fajar, kenaikan gaji bertanggal, dan keterampilan. Titik awal: awal.
import { alur, menuAtas, menuKiri, pastikan, potret, simpanForm, tenang } from './pustaka.mjs';
import { bukaBaris, catat, formulir, jendela, klikTombol, sebagai, tab, tulis } from './bantu-kantor.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'nina');
  await menuKiri(hal, 'Karyawan');
  await bukaBaris(hal, 'Fajar');
  await tulis(hal, 'mobile_phone', '+62 812 5550 0707');
  await simpanForm(hal);
  await potret(hal, 'karyawan/01-data', { tanda: [[hal.locator('div[name=mobile_phone]').first(), 'dalam'], [hal.getByRole('tab', { name: 'Penggajian', exact: true }), 'atas'], [hal.locator('div[name=wage]').first(), 'dalam']] });
  await tab(hal, 'Lanjutkan');
  await hal.getByText('Pick a skill from the list').first().click();
  await jendela(hal).waitFor();
  await jendela(hal).getByText('Teknis', { exact: true }).click();
  await tenang(hal);
  await jendela(hal).getByText('Pemasangan AC', { exact: true }).click();
  await jendela(hal).getByText('Mahir', { exact: true }).click();
  await tenang(hal);
  await potret(hal, 'karyawan/02-keterampilan', { tanda: [[jendela(hal).getByText('Teknis', { exact: true }), 'atas'], [jendela(hal).getByText('Pemasangan AC', { exact: true }), 'kiri'], [jendela(hal).getByText('Mahir', { exact: true }), 'bawah']] });
  await klikTombol(hal, 'Simpan & Tutup', jendela(hal));
  await simpanForm(hal).catch(() => {});
  // kenaikan gaji mulai 1 Februari 2027 sebagai versi baru
  const versi = formulir(hal).locator('button:has(.oi[data-icon=add])').first();
  await versi.click();
  await tenang(hal);
  const kalender = hal.locator('.o_datetime_picker');
  for (let i = 0; i < 24 && !(await kalender.innerText()).includes('Feb 2027'); i++) { await kalender.locator('.o_next').click(); await hal.waitForTimeout(150); }
  await kalender.locator('.o_date_item_cell:not(.o_out_of_range)').getByText('1', { exact: true }).first().click();
  await tenang(hal);
  await catat(hal, 'VERSI', '.o_form_view', 500);
  await tab(hal, 'Penggajian');
  await tulis(hal, 'wage', '6500000');
  await simpanForm(hal).catch(() => {});
  await catat(hal, 'VERSI2', '.o_form_view', 700);
  await potret(hal, 'karyawan/03-versi', { tanda: [[versi, 'bawah'], [hal.locator('div[name=wage]').first(), 'dalam']] });
  await menuAtas(hal, 'Laporan', 'Inventaris Ketrampilan');
  await catat(hal, 'KET', '.o_list_view, .o_view_nocontent', 500);
  await hal.locator('.o_group_header').first().click().catch(() => {});
  await tenang(hal);
  await hal.locator('.o_group_header').nth(1).click().catch(() => {});
  await tenang(hal);
  await pastikan(hal, '.o_list_view', ['Teknis', 'Fajar', 'Mahir']);
  await potret(hal, 'karyawan/04-inventaris');
});
