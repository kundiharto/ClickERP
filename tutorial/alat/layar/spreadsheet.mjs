// Bab "Spreadsheet dan dashboard analitik". Layarnya memuat kanvas, jadi jalankan dua kali: biasa dan TEMA=gelap. Mulai dari "awal".
import { alur, tenang } from './pustaka.mjs';
import { foto, kancing, menuLagi, sebagai, sepi } from './bantu-jual.mjs';

await alur(async (hal) => {
  const jendela = hal.locator('.modal').first();
  await sebagai(hal, 'ratna', 'Dokumen');
  await menuLagi(hal, 'Spreadsheet Baru');
  await jendela.waitFor(); await tenang(hal);
  console.log('TEMPLAT', await jendela.locator('[name=template]').first().evaluate((e) => e.innerText + ' :: ' + [...e.querySelectorAll('option')].map((o) => o.textContent).join(',')));
  const t = jendela.locator('[name=template]').first();
  if (await t.locator('select').count()) await t.locator('select').selectOption({ label: 'Rekap Penjualan per Pelanggan' });
  else { await t.locator('input').first().click(); await tenang(hal); console.log('MENU', await hal.locator('.o_select_menu_item').allInnerTexts()); await hal.locator('.o_select_menu_item').filter({ hasText: 'Rekap Penjualan per Pelanggan' }).first().click(); }
  await tenang(hal);
  console.log('BARU', (await jendela.innerText()).replace(/\s*\n+\s*/g, ' | '));
  await foto(hal, 'spreadsheet/01-baru', { tanda: [[t, 'bawah'], [kancing(hal, 'Buat dan Buka', '.modal'), 'bawah']] });
  await kancing(hal, 'Buat dan Buka', '.modal').click();
  await hal.waitForSelector('.o-spreadsheet', { timeout: 60000 });
  await sepi(hal); await hal.waitForTimeout(2500);
  console.log('LEMBAR', (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 500));
  await foto(hal, 'spreadsheet/02-lembar');
  await sebagai(hal, 'ratna', 'Analitik');
  await hal.waitForTimeout(4000); await sepi(hal);
  console.log('DASHBOARD', (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  await foto(hal, 'spreadsheet/03-dashboard');
});
