// Gambar Pusat Panduan untuk mode Dibantu dan simulasi (MGT-L4-12). Dipotret sesudah panduan-bagi.mjs, dengan data 81_panduan_dibantu.py.
import { alur } from './pustaka.mjs';
import { beres, buka, foto, kancing, klik, nomor, semua } from './bantu-panduan.mjs';

await alur(async (hal) => {
  await semua(hal, {
    'MGT-L4-12': async () => {
      await buka(hal, 'ratna', 'action-clickerp_sales_allocation.action_simulation');
      await klik(hal, 'Bandingkan Beberapa Susunan');
      const susunan = hal.locator('.o_field_widget[name=option_ids]');
      await susunan.locator('.o_data_row').first().waitFor({ timeout: 60000 });
      await susunan.evaluate((b) => b.scrollIntoView({ block: 'center' }));
      await foto(hal, 'bagi-susunan', [[kancing(hal, 'Bandingkan Beberapa Susunan'), 'kanan'], [susunan.locator('th[data-name=best]'), 'atas'], [susunan.getByRole('button', { name: 'Pakai' }).nth(1), 'kanan']]);
      await buka(hal, 'ratna', 'action-clickerp_sales_allocation.action_simulation');
      await klik(hal, 'Jalankan');
      await hal.waitForSelector('.o_field_widget[name=line_ids] .o_data_row', { timeout: 60000 });
      await beres(hal);
      const hasil = hal.locator('.o_field_widget[name=line_ids]');
      await hasil.evaluate((b) => b.scrollIntoView({ block: 'end' }));
      await foto(hal, 'bagi-simulasi', [[kancing(hal, 'Jalankan'), 'bawah'], [hasil.locator('th[data-name=proposed]'), 'atas'], [kancing(hal, 'Jadikan Aturan yang Berlaku'), 'bawah']]);
      await buka(hal, 'ratna', `action-clickerp_pi_inquiry.action_pi_inquiry/${nomor[`g_masuk_${process.env.MASUK ?? '18'}`]}`);
      await foto(hal, 'bagi-dibantu', [[kancing(hal, 'Serahkan ke Usulannya'), 'bawah'], [kancing(hal, 'Pilih yang Lain'), 'bawah'], [kancing(hal, 'Biarkan'), 'kanan']]);
    },
  });
});
