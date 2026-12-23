// Bab aplikasi/perencanaan-produksi: jadwal Gantt dan panel kontrol (Agus), jadwal induk (Ratna mendaftarkan produknya). Mulai dari "awal".
import { alur, baru, menuAtas, menuKiri, pastikan, potret } from './pustaka.mjs';
import { orderProduksi, sebagai, tekan, tenang } from './bantu-app.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'agus', 'Manufaktur');
  await orderProduksi(hal, 4);
  await tekan(hal, 'Rencana');
  await menuKiri(hal, 'Manufaktur');
  await orderProduksi(hal, 2);
  await menuAtas(hal, 'Perencanaan', 'Jadwal Produksi (Gantt)');
  const papan = hal.locator('.pl_root');
  await papan.getByText('Hari', { exact: true }).click();
  await tenang(hal);
  await pastikan(hal, '.pl_side', ['Belum Dijadwalkan 1', 'WH/MO/00003']);
  const jadwalkan = papan.locator('.pl_unsched').getByText('Jadwalkan', { exact: true });
  await potret(hal, 'perencanaan-produksi/01-gantt', { tanda: [[papan.locator('.pl_labels .pl_label').first(), 'bawah'], [papan.locator('.pl_unsched').first(), 'kiri'], [jadwalkan, 'bawah']] });
  await jadwalkan.click();
  await tenang(hal);
  await pastikan(hal, '.pl_side', 'Belum Dijadwalkan 0');
  await menuAtas(hal, 'Laporan', 'Panel Kontrol');
  await potret(hal, 'perencanaan-produksi/02-panel', {});

  await sebagai(hal, 'ratna', 'Manufaktur');
  await menuAtas(hal, 'Perencanaan', 'Jadwal Induk Produksi (MPS)');
  await hal.getByText('Atur Produk').first().click();
  await tenang(hal);
  await baru(hal);
  await hal.locator('.o_selected_row [name=product_id] input').fill('SK-200');
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'Pembersih' }).first().click();
  await tenang(hal);
  await hal.locator('.o_selected_row [name=safety_stock] input').fill('2');
  await hal.locator('.o_control_panel').getByRole('button', { name: 'Simpan' }).first().click();
  await tenang(hal);
  await sebagai(hal, 'agus', 'Manufaktur');
  await menuAtas(hal, 'Perencanaan', 'Jadwal Induk Produksi (MPS)');
  const ramalan = hal.locator('.mps_group .mps_edit').nth(2).locator('input');
  await ramalan.fill('10');
  await hal.keyboard.press('Tab');
  await tenang(hal);
  console.log((await hal.locator('.mps_table').innerText()).replace(/\s*\n\s*/g, ' | ').slice(0, 1500));
  const isi = hal.locator('.mps_group').getByRole('button').first();
  await potret(hal, 'perencanaan-produksi/03-mps', { tanda: [[ramalan, 'kiri'], [hal.locator('.mps_replenish .mps_edit').nth(2), 'bawah'], [isi, 'bawah']] });
  await isi.click();
  await tenang(hal);
  console.log((await hal.locator('.mps_table').innerText()).replace(/\s*\n\s*/g, ' | ').slice(0, 1500));
  await menuKiri(hal, 'Manufaktur');
  console.log((await hal.locator('.o_list_view').innerText()).replace(/\s*\n\s*/g, ' | ').slice(0, 600));
});
