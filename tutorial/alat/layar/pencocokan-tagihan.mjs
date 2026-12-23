// Bab aplikasi/tagihan-vendor, bagian pencocokan: Administrator menahan tagihan yang tidak cocok, tagihan DMD-0455 datang dengan harga
// lebih mahal, Maya meminta pengecualian, Ratna menyetujui, Maya membayar. Mulai dari "aplikasi".
import { ALAMAT, alur, menuAtas, pastikan, simpanForm, tombol } from './pustaka.mjs';
import { diModal, isiKolom, isiSel, tab, tekan, tekanModal, tenang } from './bantu-app.mjs';
import { bukaBaris, foto, gulirAtas, gulirKe, kancing, menuLagi, sebagai } from './bantu-jual.mjs';

const TAB = 'Pencocokan';

await alur(async (hal) => {
  const f = hal.locator('.o_form_view');
  await sebagai(hal, 'admin', 'Persetujuan');
  await menuLagi(hal, 'Konfigurasi', 'Kategori Persetujuan');
  await bukaBaris(hal, 'Pengecualian Pencocokan Tagihan');
  await tab(hal, 'Approver');
  await f.getByText('Tambahkan baris').first().click();
  await hal.locator('.o_selected_row [name=user_id] input').fill('Ratna');
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'Ratna' }).first().click();
  await tenang(hal);
  await simpanForm(hal);
  await pastikan(hal, '.o_form_view', ['Pengecualian Pencocokan Tagihan', 'Ratna Wijaya']);

  await hal.goto(`${ALAMAT}/odoo/settings`, { timeout: 60000 });
  await hal.locator('.app_settings_block').first().waitFor({ timeout: 240000 });
  await tenang(hal);
  await hal.locator('.settings_tab .tab', { hasText: /Purchase|Pembelian/ }).first().click();
  await tenang(hal);
  const atur = hal.locator('#clickerp_purchase_match');
  await gulirKe(hal, atur);
  await atur.getByText('Menahan pembayaran').click();
  await tenang(hal);
  console.log('SETELAN', (await atur.innerText()).replace(/\s*\n+\s*/g, ' | '));
  await foto(hal, 'tagihan-vendor/06-pengaturan', { tanda: [[atur.getByText('Menahan pembayaran'), 'kanan'], [atur.locator('[name=match_price_tolerance]').first(), 'kanan']] });
  await hal.locator('.o_form_button_save, .o_control_panel button:has-text("Simpan")').first().click();
  await hal.waitForTimeout(3000);
  await tenang(hal);

  await sebagai(hal, 'wulan', 'Inventaris');
  await hal.locator('.o_kanban_record', { hasText: 'Penerimaan' }).first().getByRole('button').first().click();
  await tenang(hal);
  await bukaBaris(hal, 'Dingin Makmur');
  await tekan(hal, 'Validasi');

  await sebagai(hal, 'bayu', 'Pembelian');
  await menuAtas(hal, 'Order', 'Order Pembelian');
  await hal.locator('.o_data_row', { hasText: 'P00003' }).first().locator('.o_list_record_selector input').check();
  await hal.getByRole('button', { name: 'Buat Tagihan', exact: true }).first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);

  await sebagai(hal, 'maya', 'Keuangan & Akuntansi');
  await menuAtas(hal, 'Vendor', 'Tagihan');
  await hal.locator('.o_data_row', { hasText: '17.760.000,00' }).locator('td.o_data_cell').nth(1).click();
  await hal.waitForSelector('.o_form_view .o_data_row');
  await tenang(hal);
  await isiKolom(hal, 'ref', 'DMD-0455');
  await isiSel(hal, 0, 'price_unit', '3400000');
  await hal.locator('[name=invoice_date] input, [name=invoice_date] button').first().click();
  await hal.locator('.o_datetime_picker .o_today').first().click();
  await hal.keyboard.press('Escape');
  await tenang(hal);
  await simpanForm(hal);
  await tekan(hal, 'Konfirmasi');
  await pastikan(hal, '.o_form_view', '18.870.000,00');
  await tab(hal, TAB);
  await pastikan(hal, '.o_form_view', 'Tidak Cocok');
  console.log('TAB', (await f.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1800));
  await gulirKe(hal, f.locator('[name=match_details]').first());
  await foto(hal, 'tagihan-vendor/07-tidak-cocok', { tanda: [[f.locator('[name=match_details] tbody tr').first(), 'bawah']] });
  await gulirAtas(hal);
  await tombol(hal, 'Bayar').click();
  await hal.waitForSelector('.modal');
  await tenang(hal);
  console.log('TOLAK', (await hal.locator('.modal').innerText()).replace(/\s*\n+\s*/g, ' | '));
  await hal.locator('.modal footer button').first().click();
  await tenang(hal);
  await tekan(hal, 'Minta Pengecualian', { ulang: false });
  if (await hal.locator('.modal').isVisible()) { console.log('MINTA', (await hal.locator('.modal').innerText()).replace(/\s*\n+\s*/g, ' | ')); await tekanModal(hal, (await diModal(hal, 'Ok').isVisible()) ? 'Ok' : 'Kirim'); }
  console.log('SESUDAH', (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 500));

  await sebagai(hal, 'ratna', 'Persetujuan');
  await menuLagi(hal, 'Manajer', 'Persetujuan untuk Ditinjau');
  await bukaBaris(hal, 'Pengecualian tagihan');
  await foto(hal, 'tagihan-vendor/09-setujui', { tanda: [[kancing(hal, 'Setujui'), 'bawah'], [kancing(hal, 'Tolak'), 'bawah']] });
  await tekan(hal, 'Setujui');
  console.log('PUTUSAN', (await f.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 500));

  await sebagai(hal, 'maya', 'Keuangan & Akuntansi');
  await menuAtas(hal, 'Vendor', 'Tagihan');
  await bukaBaris(hal, 'DMD-0455');
  await tombol(hal, 'Bayar').click();
  await tenang(hal);
  await hal.locator('.modal [name=amount]').first().waitFor();
  await pastikan(hal, '.modal', 'Tanggal Pembayaran');
  console.log('BISA DIBAYAR');
});
