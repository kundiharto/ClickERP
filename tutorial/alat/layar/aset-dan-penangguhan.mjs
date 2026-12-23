// Bab aplikasi/aset-dan-penangguhan: Maya mencatat mesin sebagai aset, memposting penyusutan, lalu membagi premi asuransi setahun. Mulai dari "awal".
import { alur, baru, menuAtas, pastikan, pilih, potret, simpanForm, tombol } from './pustaka.mjs';
import { gulirKe, isiKolom, menuLagi, sebagai, tekan, tenang } from './bantu-app.mjs';

const isiTanggal = async (hal, wadah, kolom, nilai, akhir) => {
  await wadah.locator(`[name=${kolom}] input, [name=${kolom}] button`).first().click();
  await wadah.locator(`[name=${kolom}] input`).first().fill(nilai);
  if (akhir) await hal.locator('.o_form_view .oe_title').first().click(); // Enter di kolom terakhir menambah baris kosong
  else await hal.keyboard.press('Enter');
  await tenang(hal);
};

await alur(async (hal) => {
  await sebagai(hal, 'maya', 'Keuangan & Akuntansi');
  await menuLagi(hal, 'Akuntansi', 'Aset');
  await baru(hal);
  await isiKolom(hal, 'name', 'Mesin Press Rangka');
  await isiKolom(hal, 'original_value', '48000000');
  await isiTanggal(hal, hal, 'acquisition_date', '01/11/2026');
  await isiKolom(hal, 'method_number', '48');
  await hal.locator('div[name=method_period] input').first().click();
  await hal.locator('.o_select_menu_menu, .o-dropdown--menu').getByText('Bulan', { exact: true }).first().click();
  await tenang(hal);
  await pilih(hal, 'account_asset_id', '12210610');
  await pilih(hal, 'account_depreciation_id', '12281610');
  await pilih(hal, 'account_depreciation_expense_id', '67100130');
  await pilih(hal, 'journal_id', 'Operasi', 'Operasi Lain-lain');
  await simpanForm(hal);
  await potret(hal, 'aset-dan-penangguhan/01-aset', { tanda: [[hal.locator('div[name=original_value]').first(), 'kanan'], [hal.locator('div[name=method_number]').locator('..'), 'kanan'], [hal.locator('div[name=account_asset_id]').first(), 'kiri']] });
  await tekan(hal, 'Hitung Penyusutan');
  await tekan(hal, 'Konfirmasi');
  await tekan(hal, 'Posting Penyusutan Jatuh Tempo');
  await pastikan(hal, '.o_form_view', ['Disusutkan Rp 1.000.000,00', 'Nilai Buku Rp 47.000.000,00']);
  await hal.locator('.o_form_view thead th', { hasText: 'Tanggal' }).first().click(); // jadwal terbaru di atas; diurutkan dari yang terlama
  await tenang(hal);
  await gulirKe(hal, hal.locator('.o_data_row').nth(1));
  await potret(hal, 'aset-dan-penangguhan/02-papan', { tanda: [[hal.locator('.o_data_row').first().locator('td[name=state]'), 'kanan']] });

  await menuAtas(hal, 'Vendor', 'Tagihan');
  await baru(hal);
  await pilih(hal, 'partner_id', 'Karya Teknik', 'Karya Teknik');
  await isiKolom(hal, 'ref', 'ASR-2026');
  await hal.locator('[name=invoice_date] input, [name=invoice_date] button').first().click();
  await hal.locator('.o_datetime_picker .o_today').first().click();
  await hal.keyboard.press('Escape');
  await hal.getByText('Tambahkan baris', { exact: true }).first().click();
  await tenang(hal);
  const baris = hal.locator('.o_data_row').first();
  await baris.locator('td[name=account_id]').click();
  await baris.locator('td[name=account_id] input').fill('65110050');
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: '65110050' }).first().click();
  await tenang(hal);
  await baris.locator('td[name=price_unit]').click();
  await baris.locator('td[name=price_unit] input').fill('12000000');
  await hal.keyboard.press('Tab');
  await tenang(hal);
  for (const [kolom, nilai] of [['deferred_start_date', '01/12/2026'], ['deferred_end_date', '30/11/2027']]) {
    await baris.locator(`td[name=${kolom}]`).click();
    await isiTanggal(hal, baris, kolom, nilai, kolom === 'deferred_end_date');
  }
  await simpanForm(hal);
  await tombol(hal, 'Batal').waitFor();
  await tenang(hal);
  await potret(hal, 'aset-dan-penangguhan/03-penangguhan', { tanda: [[baris.locator('td[name=price_unit]'), 'bawah'], [baris.locator('td[name=deferred_start_date]'), 'bawah'], [baris.locator('td[name=deferred_end_date]'), 'bawah']] });
  await tekan(hal, 'Konfirmasi');
  await hal.locator('button[name=action_view_deferred_moves]').click();
  await tenang(hal);
  await menuLagi(hal, 'Laporan', 'Beban Dibayar di Muka');
  await potret(hal, 'aset-dan-penangguhan/04-laporan');
});
