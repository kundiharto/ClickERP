// Bab "Studio": Ratna membuat laporan penjualan per pelanggan dan satu otomasi pengingat; admin melihat kolom kustom. Mulai dari "awal".
import { alur, tenang } from './pustaka.mjs';
import { foto, kancing, menuLagi, sebagai, sepi, tekan } from './bantu-jual.mjs';

await alur(async (hal) => {
  const jendela = hal.locator('.modal').first();
  const pilihan = async (kolom, teks) => {
    const w = jendela.locator(`[name=${kolom}]`).first();
    if (await w.locator('.o_model_field_selector').count()) {
      await w.locator('.o_model_field_selector').click();
      await hal.locator('.o_model_field_selector_popover input').fill(teks);
      await hal.waitForTimeout(500);
      await hal.locator('.o_model_field_selector_popover_item_name').getByText(teks, { exact: true }).first().click();
    } else if (await w.locator('select').count()) await w.locator('select').selectOption({ label: teks });
    else { await w.locator('input').first().click(); await hal.locator('.o_select_menu_item, .o-dropdown-item, .o-autocomplete--dropdown-menu a').filter({ hasText: teks }).first().click(); }
    await sepi(hal); await tenang(hal);
  };
  const isi = async (tanda, n = 1200) => console.log(tanda, (await jendela.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, n));
  await sebagai(hal, 'ratna', 'Studio');
  await kancing(hal, 'Laporan Baru', '.o_action_manager').click();
  await jendela.waitFor(); await tenang(hal);
  console.log('DATA', await jendela.locator('[name=model_name]').first().evaluate((e) => e.innerHTML.slice(0, 1500)));
  await jendela.locator('[name=name] input').fill('Penjualan per pelanggan');
  await pilihan('model_name', 'Order Penjualan');
  await isi('LAPORAN');
  console.log('KOLOM', await jendela.locator('[name=group_field]').first().evaluate((e) => e.innerHTML.slice(0, 1500)));
  await pilihan('group_field', 'Pelanggan');
  await pilihan('measure_field', 'Total');
  await isi('LAPORAN2');
  await foto(hal, 'studio/01-laporan', { tanda: [[jendela.locator('[name=model_name]').first(), 'bawah'], [jendela.locator('[name=group_field]').first(), 'atas'], [jendela.locator('[name=measure_field]').first(), 'bawah'], [kancing(hal, 'Buat dan Buka', '.modal'), 'bawah']] });
  await kancing(hal, 'Buat dan Buka', '.modal').click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await sepi(hal); await tenang(hal); await hal.waitForTimeout(1200);
  console.log('HASIL', (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  await foto(hal, 'studio/02-hasil');

  await sebagai(hal, 'ratna', 'Studio');
  await menuLagi(hal, 'Otomasi');
  await kancing(hal, 'Otomasi Baru', '.o_action_manager').click();
  await jendela.waitFor(); await tenang(hal);
  await jendela.locator('[name=name] input').fill('Periksa pesanan baru');
  await pilihan('model_name', 'Order Penjualan');
  await pilihan('schedule', 'Setiap hari');
  await pilihan('action_type', 'Buat aktivitas');
  await jendela.locator('[name=text] input, [name=text] textarea').first().fill('Periksa pesanan ini: {display_name}');
  await hal.keyboard.press('Tab'); await sepi(hal); await tenang(hal);
  await isi('OTOMASI', 2000);
  await foto(hal, 'studio/03-otomasi', { tanda: [[jendela.locator('[name=schedule]').first(), 'bawah'], [jendela.locator('[name=action_type]').first(), 'bawah'], [kancing(hal, 'Aktifkan Otomasi', '.modal'), 'bawah']] });
  await kancing(hal, 'Aktifkan Otomasi', '.modal').click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await sepi(hal); await tenang(hal);
  console.log('AKTIF', (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  if (await kancing(hal, 'Jalankan sekarang').isVisible().catch(() => false)) await tekan(hal, 'Jalankan sekarang');
  await foto(hal, 'studio/04-riwayat');
  await sebagai(hal, 'admin', 'Studio');
  await menuLagi(hal, 'Kolom Kustom');
  await kancing(hal, 'Kolom Baru', '.o_action_manager').click();
  await jendela.waitFor(); await tenang(hal);
  await isi('KOLOMBARU');
  await foto(hal, 'studio/05-kolom');
});
