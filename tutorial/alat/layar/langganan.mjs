// Bab "Langganan": klinik berlangganan servis 4 AC per tahun. Mulai dari titik simpan "jual": "dipajaki" ditambah alat/data/50_penjualan_pemasaran.py.
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { alur, baru, isiBaris, menuKiri, muatUlang, pastikan, pilih, simpanForm, tenang } from './pustaka.mjs';
import { bukaBaris, diModal, foto, gulirKe, kancing, menuLagi, sebagai, tab, tekan } from './bantu-jual.mjs';

const alat = fileURLToPath(new URL('..', import.meta.url));

await alur(async (hal) => {
  await sebagai(hal, 'dimas', 'Langganan');
  await baru(hal);
  await pilih(hal, 'partner_id', 'Klinik', 'PT Klinik Sehat Bersama');
  await pilih(hal, 'plan_id', 'Tahunan');
  await isiBaris(hal, 'Tambahkan Baris', [['Paket Servis', 4]], 'product_uom_qty');
  await simpanForm(hal);
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', ['S00003', 'Penawaran langganan', '2.400.000,00', '264.000,00', '2.664.000,00']);
  await foto(hal, 'langganan/01-penawaran', { tanda: [[hal.locator('div[name=plan_id]').first(), 'kanan'], [hal.locator('.o_data_row [data-field-name=product_uom_qty], .o_data_row [name=product_uom_qty]').first()], [kancing(hal, 'Konfirmasi'), 'bawah']] });
  await tekan(hal, 'Konfirmasi');
  await muatUlang(hal);
  await tekan(hal, 'Upsell');
  await pastikan(hal, '.modal', 'harus sudah ditagih sebelum dapat di-upsell');
  await hal.keyboard.press('Escape');

  // Penagihan malam: di server uji pekerjaan terjadwal dimatikan, jadi dijalankan sekali di sini.
  let hasil = '';
  for (let i = 0; i < 3 && !hasil.includes('Faktur langganan ada: 1'); i++) { // bentrok dengan server yang sedang jalan: ulangi
    hasil = execFileSync(`${alat}/server_uji.sh`, ['shell', `${alat}/data/51_tagih_langganan.py`], { stdio: ['ignore', 'pipe', 'pipe'] }).toString();
  }
  if (!hasil.includes('Faktur langganan ada: 1')) throw new Error(`Penagihan gagal: ${hasil}`);
  await menuKiri(hal, 'Langganan');
  await bukaBaris(hal, 'S00003');
  await tab(hal, 'Langganan');
  await pastikan(hal, '.o_form_view', ['Rp 200.000,00', 'Rp 2.400.000,00']);
  const mrr = hal.locator('.o_form_view [name=sub_mrr]').first();
  await gulirKe(hal, hal.locator('.o_form_view [name=sub_next_invoice_date]').first());
  await foto(hal, 'langganan/02-berjalan', { tanda: [[hal.getByRole('button', { name: /Faktur Langganan/ }).first(), 'kanan'], [hal.locator('.o_form_view [name=sub_next_invoice_date]').first(), 'kanan'], [mrr, 'kanan'], [kancing(hal, 'Tutup Langganan'), 'bawah']] });
  await hal.getByRole('button', { name: /Faktur Langganan/ }).first().click();
  await tenang(hal);
  await pastikan(hal, '.o_list_view', ['INV/2026/00002', '2.664.00', 'Terekam']);

  await menuKiri(hal, 'Langganan');
  await bukaBaris(hal, 'S00003');
  await tekan(hal, 'Tutup Langganan');
  const jendela = hal.locator('.modal');
  await jendela.locator('[name=reason_id] input').first().click();
  await tenang(hal);
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'Tidak lagi dipakai' }).first().click();
  await foto(hal, 'langganan/03-tutup', { tanda: [[jendela.locator('[name=reason_id]').first(), 'kanan'], [jendela.locator('[name=at_end_of_period]').first(), 'kanan'], [diModal(hal, 'Batal'), 'kanan']] });
  await diModal(hal, 'Batal').click();
  await tenang(hal);

  await menuLagi(hal, 'Laporan', 'Rincian MRR');
  await hal.locator('.o_pivot').getByText('Rp 2.400.000,00').first().waitFor();
  await foto(hal, 'langganan/04-mrr', { potong: { x: 0, y: 0, width: 1280, height: 420 } });
});
