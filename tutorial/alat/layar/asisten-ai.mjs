// Bab "Asisten AI dan rekomendasi": rekomendasi di bilah atas, panel Tanya AI tanpa kunci, usulan, dan anomali. Mulai dari "awal".
import { alur } from './pustaka.mjs';
import { foto, menuLagi, sebagai, sepi } from './bantu-jual.mjs';

await alur(async (hal) => {
  const teks = async (tanda, p = '.o_action_manager') => console.log(tanda, (await hal.locator(p).last().innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1300));
  await sebagai(hal, 'ratna', 'Penjualan');
  await hal.locator('.clickerp_insights_btn').click();
  await hal.waitForTimeout(1500); await sepi(hal);
  await teks('REKOMENDASI', '.clickerp_insights_panel');
  await foto(hal, 'asisten-ai/01-rekomendasi', { tanda: [[hal.locator('.clickerp_insights_btn'), 'bawah'], [hal.locator('.clickerp_insights_panel').getByText('Tinjau').first(), 'bawah'], [hal.locator('.clickerp_insights_panel').getByText('Tunda').first(), 'bawah']] });
  await hal.keyboard.press('Escape');
  await hal.locator('.clickerp_ai_systray').click();
  await hal.waitForTimeout(1500);
  await teks('TANYA', '.modal, .o_dialog');
  await foto(hal, 'asisten-ai/02-tanya');
  await sebagai(hal, 'ratna', 'AI');
  await teks('USULAN');
  await menuLagi(hal, 'Kebijakan Agen'); await teks('KEBIJAKAN');
  await foto(hal, 'asisten-ai/03-kebijakan');
  await menuLagi(hal, 'Anomali'); await teks('ANOMALI');
  await sebagai(hal, 'admin', 'AI');
  await menuLagi(hal, 'Pengaturan');
  await teks('PENGATURAN');
  await foto(hal, 'asisten-ai/04-pengaturan');
});
