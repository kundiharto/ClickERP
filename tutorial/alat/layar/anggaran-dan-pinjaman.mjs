// Bab aplikasi/anggaran-dan-pinjaman: Maya membuat anggaran kantor, membebankan tagihan ke sana, lalu mencatat pinjaman bank.
// Mulai dari titik simpan "analitik" (awal + alat/data/61_analitik.py): alat/layar/jepret.sh anggaran-dan-pinjaman analitik
import { alur, baru, isiBaris, pastikan, pilih, potret, simpanForm } from './pustaka.mjs';
import { bukaBaris, isiKolom, menuLagi, sebagai, tekan, tenang } from './bantu-app.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'maya', 'Keuangan & Akuntansi');
  await menuLagi(hal, 'Akuntansi', 'Anggaran Analitik');
  await baru(hal);
  await isiKolom(hal, 'name', 'Anggaran Kantor 2026');
  await hal.getByText('Tambahkan baris', { exact: true }).first().click();
  await tenang(hal);
  const baris = hal.locator('.o_data_row').first();
  await baris.locator('td[name=account_id] input').fill('Kantor');
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'Kantor' }).first().click();
  await tenang(hal);
  await baris.locator('td[name=budget_amount]').click();
  await baris.locator('td[name=budget_amount] input').fill('24000000');
  await hal.locator('.o_form_view .oe_title').first().click();
  await tenang(hal);
  await simpanForm(hal);
  await tekan(hal, 'Buka');

  await menuLagi(hal, 'Vendor', 'Tagihan');
  await baru(hal);
  await pilih(hal, 'partner_id', 'Karya Teknik', 'Karya Teknik');
  await isiKolom(hal, 'ref', 'KTM-040');
  await hal.locator('[name=invoice_date] input, [name=invoice_date] button').first().click();
  await hal.locator('.o_datetime_picker .o_today').first().click();
  await hal.keyboard.press('Escape');
  await isiBaris(hal, 'Tambahkan baris', [['Perawatan', 1]], 'quantity');
  await tenang(hal);
  const analitik = hal.locator('.o_data_row td[name=analytic_distribution]').first();
  await analitik.click();
  const jendela = hal.locator('.analytic_distribution_popup');
  await jendela.waitFor();
  await jendela.locator('input').first().fill('Kantor');
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'Kantor' }).first().click();
  await tenang(hal);
  await potret(hal, 'anggaran-dan-pinjaman/01-analitik', { tanda: [[jendela.locator('tbody tr').first(), 'atas']] });
  await hal.keyboard.press('Escape');
  await hal.locator('.o_form_view .oe_title').first().click();
  await tenang(hal);
  await simpanForm(hal);
  await tekan(hal, 'Konfirmasi');
  await pastikan(hal, '.o_form_view', ['TAGIHAN/2026/12/0003', 'Kantor']);

  await menuLagi(hal, 'Akuntansi', 'Anggaran Analitik');
  await bukaBaris(hal, 'Anggaran Kantor');
  console.log((await hal.locator('.o_form_view').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  await pastikan(hal, '.o_form_view', '1.500.000,00');
  await potret(hal, 'anggaran-dan-pinjaman/02-anggaran', { tanda: [[hal.locator('.o_data_row td[name=budget_amount]').first(), 'bawah'], [hal.locator('.o_data_row td[name=achieved_amount]').first(), 'bawah'], [hal.locator('.o_data_row td[name=achieved_percentage]').first(), 'bawah']] });

  await menuLagi(hal, 'Akuntansi', 'Pinjaman');
  await baru(hal);
  await isiKolom(hal, 'name', 'Pinjaman Mesin Press');
  await isiKolom(hal, 'amount', '48000000');
  await isiKolom(hal, 'interest_rate', '12');
  await isiKolom(hal, 'duration', '12');
  await hal.locator('[name=date] input, [name=date] button').first().click();
  await hal.locator('[name=date] input').first().fill('01/12/2026');
  await hal.keyboard.press('Enter');
  await tenang(hal);
  await pilih(hal, 'loan_account_id', '22110010');
  await pilih(hal, 'interest_account_id', '91100010');
  await pilih(hal, 'payment_account_id', '11120004');
  await simpanForm(hal);
  await tekan(hal, 'Hitung');
  await pastikan(hal, '.o_form_view', ['4.264.741,86', '3.176.902,28']);
  await hal.locator('.o_data_row').nth(2).evaluate((el) => el.scrollIntoView({ block: 'end' })); // angsuran pertama ikut terlihat
  await hal.waitForTimeout(300);
  await potret(hal, 'anggaran-dan-pinjaman/03-pinjaman', { tanda: [[hal.locator('div[name=amount]').first(), 'kanan'], [hal.locator('div[name=loan_account_id]').first(), 'kiri'], [hal.locator('.o_data_row').first(), 'bawah']] });
  await tekan(hal, 'Validasi');
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Berjalan');
});
