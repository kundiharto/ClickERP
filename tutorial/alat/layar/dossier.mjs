// Bab "Dossier dan Product 360°": melihat yang kurang, menempel spesifikasi, memeriksa nilainya. Mulai dari "awal".
import { alur, menuKiri, pastikan, tenang } from './pustaka.mjs';
import { bukaBaris, foto, gulirKe, kancing, menuLagi, sebagai, sepi, tab, tekan } from './bantu-jual.mjs';

await alur(async (hal) => {
  const f = hal.locator('.o_form_view'), kartu = hal.locator('.pi360');
  const lengkap = async () => {
    await tekan(hal, 'Product 360°');
    await kartu.locator('.pi360_head').waitFor();
    await sepi(hal);
    await tenang(hal);
  };
  await sebagai(hal, 'ratna', 'Produk Intelijen', 'Produk', 'Dossier Produk');
  await bukaBaris(hal, 'AC Split 1 PK');
  await lengkap();
  await pastikan(hal, '.pi360', ['Dossier: 0%', 'Rev. spesifikasi 1', 'Linimasa']);
  await foto(hal, 'dossier/01-360', { tanda: [[kartu.locator('[title="Kelengkapan dossier"]'), 'bawah'], [kartu.locator('.card.border-start').first(), 'dalam'], [kartu.locator('.nav-tabs'), 'dalam']] });

  // Spesifikasi ditempel dari brosur pabrik
  await kartu.getByRole('button', { name: 'Buka Produk' }).click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await tab(hal, 'Product Intelligence');
  const tempel = f.locator('.tab-pane.active textarea').first();
  await gulirKe(hal, tempel);
  await tempel.fill('Catu daya: 220 V, 1 fasa\nBerat: 9 kg\nSuhu operasi: 16-43 °C');
  await f.locator('.tab-pane.active button').filter({ hasText: 'Baca Teks' }).first().click();
  const terapkan = f.locator('.tab-pane.active').getByRole('button', { name: 'Terapkan', exact: true });
  await terapkan.waitFor();
  await sepi(hal);
  await tenang(hal);
  await gulirKe(hal, terapkan);
  await foto(hal, 'dossier/02-tempel', { tanda: [[tempel, 'kanan'], [terapkan, 'bawah']] });
  await terapkan.click();
  await sepi(hal);
  await tenang(hal);
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k1.png` });

  // Fajar memeriksa angkanya
  await sebagai(hal, 'fajar', 'Produk Intelijen', 'Produk', 'Spesifikasi Produk');
  await pastikan(hal, '.o_list_view', ['Catu daya', 'Berat', 'Suhu operasi']);
  await foto(hal, 'dossier/03-periksa', { potong: { x: 0, y: 0, width: 1280, height: 330 }, tanda: [[hal.locator('.o_facet_values, .o_searchview_facet').first(), 'bawah']] });
  await menuKiri(hal, 'Produk Intelijen');
  await menuLagi(hal, 'Produk', 'Dossier Produk');
  await bukaBaris(hal, 'AC Split 1 PK');
  await lengkap();
  await kartu.locator('.nav-tabs').getByText('Teknis', { exact: true }).click();
  await sepi(hal);
  await tenang(hal);
  console.log((await kartu.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1800));
  await pastikan(hal, '.pi360', ['220 V', '9']);
  await foto(hal, 'dossier/04-teknis', { tanda: [[kartu.locator('[title="Kelengkapan dossier"]'), 'bawah']] });
});
