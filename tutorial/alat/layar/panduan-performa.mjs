// Gambar Pusat Panduan untuk Performa dan Beban (MGT-L4-11). Datanya dari alat/data/79_panduan_performa.py.
import { alur } from './pustaka.mjs';
import { menuLagi } from './bantu-jual.mjs';
import { beres, buka, foto, nomor, semua } from './bantu-panduan.mjs';

// Lewat menunya, seperti pengguna: membuka alamat aksinya langsung memunculkan dialog konfirmasi bawaan.
const daftar = async (hal) => {
  await buka(hal, 'ratna', 'action-clickerp_sales_marketing_report.action_target');
  await menuLagi(hal, 'Performa dan Beban');
  if (await hal.locator('.o-dropdown--menu').isVisible().catch(() => false)) await hal.locator('.o-dropdown--menu').getByText('Performa dan Beban', { exact: true }).first().click();
  await hal.waitForSelector('.o_list_view th[data-name=presence]', { timeout: 60000 });
  await beres(hal);
};
const tab = async (hal, nama) => { const t = hal.getByRole('tab', { name: nama, exact: true }); await t.click(); await beres(hal); return t; };
const orang = async (hal, nama) => { await daftar(hal); await hal.locator('.o_data_row', { hasText: nama }).locator('td[name=band]').click(); await hal.waitForSelector('.o_form_view'); await beres(hal); };

await alur(async (hal) => {
  await semua(hal, {
    'MGT-L4-11': async () => {
      await daftar(hal);
      const kepala = (nama) => hal.locator(`.o_list_view th[data-name=${nama}]`);
      await foto(hal, 'performa-daftar', [[kepala('presence'), 'atas'], [kepala('used'), 'atas'], [kepala('confidence'), 'atas']]);
      await orang(hal, 'Dimas');
      const nilai = await tab(hal, 'Dari Mana Nilainya');
      await nilai.evaluate((b) => { b.style.scrollMarginTop = '300px'; b.scrollIntoView({ block: 'start' }); });
      await foto(hal, 'performa-nilai', [[nilai, 'atas'], [hal.locator('.o_form_view [name=advice]').first(), 'bawah']]);
      await orang(hal, 'Tari');
      await foto(hal, 'performa-kapasitas', [[await tab(hal, 'Kapasitas'), 'atas'], [hal.locator('.o_form_view [name=base_points]').last(), 'bawah'], [hal.locator('.o_form_view [name=paused_until]').last(), 'bawah']]);
    },
  });
});
