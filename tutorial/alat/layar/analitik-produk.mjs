// Bab "Analitik produk": membaca kartu, saran, dan asal angka. Mulai dari "awal" (tiga permintaan lama dari data 50).
import { alur, menuKiri, pastikan, tenang } from './pustaka.mjs';
import { foto, gulirKe, menuLagi, sebagai, sepi } from './bantu-jual.mjs';

await alur(async (hal) => {
  const kartu = (nama) => hal.locator('.pi_metric_grid .card').filter({ has: hal.getByText(nama, { exact: true }) }).first();
  const saran = hal.locator('.pi_analytics .alert').filter({ hasText: 'Minta Discovery' }).first();
  const siap = async () => { await hal.locator('.pi_metric_grid .card').first().waitFor(); await sepi(hal); await tenang(hal); };
  await sebagai(hal, 'ratna', 'Produk Intelijen', 'Analitik', 'Permintaan');
  await siap();
  await pastikan(hal, '.pi_analytics', ['Permintaan pelanggan', 'Diminta 3 kali oleh 2 pelanggan']);
  await foto(hal, 'analitik-produk/01-permintaan', { tanda: [['#pi_analytics_days', 'atas'], [kartu('Permintaan tak terpenuhi').locator('a').first(), 'kanan'], [saran, 'dalam']] });

  await kartu('Permintaan yang punya produk').locator('button').first().click();
  await tenang(hal);
  await pastikan(hal, '.pi_metric_grid', 'Rumus:');
  await foto(hal, 'analitik-produk/02-arti-angka', { tanda: [[kartu('Permintaan yang punya produk').locator('button').first(), 'kiri']] });

  await kartu('Permintaan tak terpenuhi').locator('a').first().click();
  await hal.locator('.o_list_view').waitFor();
  await sepi(hal);
  await tenang(hal);
  await pastikan(hal, '.o_list_view', ['Apotek Sehat Keluarga', 'Studio Arsip Lestari', 'Pengering Udara Ruangan']);
  await foto(hal, 'analitik-produk/03-asal-angka', { potong: { x: 0, y: 0, width: 1280, height: 420 }, tanda: [[hal.getByRole('button', { name: 'Minta Discovery' }).first(), 'kiri']] });

  await menuKiri(hal, 'Produk Intelijen');
  await menuLagi(hal, 'Analitik', 'Permintaan');
  await siap();
  await hal.locator('.pi_analytics .nav-link', { hasText: 'Komersial' }).click();
  await kartu('Margin berlaku').waitFor();
  await siap();
  await pastikan(hal, '.pi_analytics', ['Margin berlaku', '20,0%', 'Tidak tersedia']);
  await gulirKe(hal, kartu('Margin berlaku'));
  await foto(hal, 'analitik-produk/04-komersial', { tanda: [[kartu('Margin berlaku').locator('.fs-2').first(), 'kanan'], [kartu('Lama pembaruan harga').getByText('Tidak tersedia'), 'kanan']] });
  await hal.locator('.pi_analytics .nav-link', { hasText: 'Sourcing' }).click();
  await kartu('Discovery berjalan').waitFor();
  await pastikan(hal, '.pi_analytics', ['Kutipan diterima', 'Belum ada data']);

  await menuLagi(hal, 'Analitik', 'Katalog Metrik');
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k9.png` });
});
