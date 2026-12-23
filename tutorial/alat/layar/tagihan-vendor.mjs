// Bab aplikasi/tagihan-vendor: Wulan menerima P00003, Bayu membuat draf tagihan, Maya memposting, membayar sekaligus, dan membuat batch. Mulai dari "awal".
import { alur, menuAtas, pastikan, potret, tombol } from './pustaka.mjs';
import { bukaBaris, diModal, isiKolom, sebagai, tekan, tekanModal, tenang } from './bantu-app.mjs';

const centang = async (hal, teks) => {
  for (const t of teks) await hal.locator('.o_data_row', { hasText: t }).first().locator('.o_list_record_selector input').check();
  await tenang(hal);
};

await alur(async (hal) => {
  await sebagai(hal, 'wulan', 'Inventaris');
  await hal.locator('.o_kanban_record', { hasText: 'Penerimaan' }).first().getByRole('button').first().click();
  await tenang(hal);
  await bukaBaris(hal, 'Dingin Makmur');
  await tekan(hal, 'Validasi');
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Selesai');

  await sebagai(hal, 'bayu', 'Pembelian');
  await menuAtas(hal, 'Order', 'Order Pembelian');
  await centang(hal, ['P00003']);
  const tagih = hal.getByRole('button', { name: 'Buat Tagihan', exact: true }).first();
  await tagih.click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await pastikan(hal, '.o_form_view', ['Pencocokan PO', '17.760.000,00']);
  await potret(hal, 'tagihan-vendor/01-draf', { tanda: [[hal.locator('.o-form-buttonbox button', { hasText: 'Pencocokan PO' }).first(), 'bawah'], [hal.locator('.o_statusbar_status')]] });

  await sebagai(hal, 'maya', 'Keuangan & Akuntansi');
  await menuAtas(hal, 'Vendor', 'Tagihan');
  await hal.locator('.o_data_row', { hasText: '17.760.000,00' }).locator('td.o_data_cell').nth(1).click();
  await hal.waitForSelector('.o_form_view .o_data_row');
  await tenang(hal);
  await isiKolom(hal, 'ref', 'DMD-0455');
  await hal.locator('[name=invoice_date] input, [name=invoice_date] button').first().click();
  await hal.locator('.o_datetime_picker .o_today').first().click();
  await hal.keyboard.press('Escape');
  await tenang(hal);
  await tekan(hal, 'Konfirmasi');
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Terekam');

  await menuAtas(hal, 'Vendor', 'Tagihan');
  await centang(hal, ['DMD-0455', 'KUP-0877', 'DMD-0412']);
  const bayar = hal.getByRole('button', { name: 'Bayar', exact: true }).first();
  await potret(hal, 'tagihan-vendor/02-pilih', { tanda: [[hal.locator('.o_data_row .o_list_record_selector').last(), 'bawah'], [bayar, 'bawah']] });
  await bayar.click();
  await diModal(hal, 'Buat Pembayaran').waitFor();
  await tenang(hal);
  await pastikan(hal, '.modal', '46.953.000,00');
  await potret(hal, 'tagihan-vendor/03-bayar', { tanda: [[hal.locator('.modal [name=group_payment]').first(), 'kanan'], [hal.locator('.modal [name=amount]').first(), 'kanan'], [diModal(hal, 'Buat Pembayaran'), 'bawah']] });
  await tekanModal(hal, 'Buat Pembayaran');

  await menuAtas(hal, 'Vendor', 'Pembayaran');
  await centang(hal, ['17.760.000,00', '14.985.000,00', '14.208.000,00']);
  await hal.getByRole('button', { name: 'Tindakan' }).first().click();
  await hal.locator('.o-dropdown--menu').getByText('Buat pembayaran batch').click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await hal.locator('div[name=export_format] input, div[name=export_format] select').first().click();
  await hal.locator('.o_select_menu_menu, .o-dropdown--menu').getByText('CSV generik').first().click();
  await tenang(hal);
  await tekan(hal, 'Validasi');
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Dikirim');
  await potret(hal, 'tagihan-vendor/04-batch', { tanda: [['.o_statusbar_status'], [hal.locator('div[name=export_file]').first(), 'kiri']] });
});
