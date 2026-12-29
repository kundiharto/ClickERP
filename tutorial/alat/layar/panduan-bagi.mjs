// Gambar Pusat Panduan untuk pembagian prospek (MGT-L4-12). Datanya dari alat/data/79_panduan_performa.py lalu 80_panduan_bagi.py.
import { alur } from './pustaka.mjs';
import { buka, foto, kancing, nomor, semua } from './bantu-panduan.mjs';

const USUL = process.env.USUL ?? '14';     // usulan yang berbeda dari kenyataannya, dengan calon yang cuti
await alur(async (hal) => {
  await semua(hal, {
    'MGT-L4-12': async () => {
      await buka(hal, 'ratna', 'action-clickerp_sales_allocation.action_compare');
      await hal.waitForSelector('.o_graph_renderer canvas');
      await hal.waitForTimeout(1500);
      await foto(hal, 'bagi-perbandingan', []);
      await buka(hal, 'ratna', `action-clickerp_sales_allocation.action_decision/${nomor[`g_usul_${USUL}`]}`);
      await foto(hal, 'bagi-usulan', [[hal.locator('.oe_title [name=reason]'), 'kanan'], [hal.locator('.o_form_view th[data-name=why]'), 'atas'], [kancing(hal, 'Buat Aturan Khusus'), 'kanan']]);
    },
  });
});
