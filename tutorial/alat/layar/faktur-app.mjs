// Bab aplikasi/faktur-dan-pembayaran: Maya membuat faktur tanpa order, mencatat bayar sebagian, lalu nota kredit. Mulai dari "awal".
import { alur, baru, isiBaris, menuAtas, muatUlang, pastikan, pilih, potret, simpanForm, tombol } from './pustaka.mjs';
import { diModal, sebagai, tekan, tenang } from './bantu-app.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'maya', 'Keuangan & Akuntansi');
  await menuAtas(hal, 'Pelanggan', 'Faktur');
  await baru(hal);
  await pilih(hal, 'partner_id', 'Kopi Sudut', 'Kopi Sudut');
  await isiBaris(hal, 'Tambahkan baris', [['AC Split', 2]], 'quantity');
  await simpanForm(hal);
  await tombol(hal, 'Batal').waitFor(); // baru tampil setelah draf tersimpan
  await tenang(hal);
  await pastikan(hal, '.o_form_view', '8.880.000,00');
  await potret(hal, 'faktur-app/01-draf', { tanda: [[hal.locator('div[name=partner_id]').first(), 'kanan'], [hal.locator('.o_data_row').first(), 'bawah'], [tombol(hal, 'Konfirmasi'), 'bawah']] });
  await tekan(hal, 'Konfirmasi');
  await pastikan(hal, '.o_form_view', 'INV/2026/00002');

  await tombol(hal, 'Bayar').click();
  await diModal(hal, 'Buat Pembayaran').waitFor();
  await tenang(hal);
  await hal.locator('.modal [name=amount] input').fill('4440000');
  await hal.keyboard.press('Tab');
  await tenang(hal);
  await potret(hal, 'faktur-app/02-bayar-sebagian', { tanda: [[hal.locator('.modal [name=journal_id]').first(), 'atas'], [hal.locator('.modal [name=amount]').first(), 'atas'], [diModal(hal, 'Buat Pembayaran'), 'bawah']] });
  await diModal(hal, 'Buat Pembayaran').click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', ['SEBAGIAN', 'Jumlah Belum Dibayar Rp 4.440.000,00']);
  await hal.locator('.o_payment_label, [name=amount_residual]').last().evaluate((e) => e.scrollIntoView({ block: 'center' }));
  await tenang(hal);
  await potret(hal, 'faktur-app/03-sebagian', { tanda: [[hal.locator('[name=payment_ids], [name=invoice_payments_widget]').first(), 'kiri'], [hal.locator('[name=amount_residual]').last(), 'bawah']] });

  await tombol(hal, 'Nota Kredit').click();
  await diModal(hal, 'Reverse').waitFor();
  await hal.locator('.modal [name=reason] input').fill('Satu unit batal dibeli');
  await tenang(hal);
  await diModal(hal, 'Reverse').click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await tenang(hal);
  const jumlah = hal.locator('.o_data_row td[name=quantity]').first();
  await jumlah.click();
  await jumlah.locator('input').fill('1');
  await hal.keyboard.press('Tab');
  await simpanForm(hal);
  await pastikan(hal, '.o_form_view', '4.440.000,00');
  await potret(hal, 'faktur-app/04-nota-kredit', { tanda: [[jumlah, 'kiri'], [tombol(hal, 'Konfirmasi'), 'bawah']] });
  await tekan(hal, 'Konfirmasi');
  await pastikan(hal, '.o_form_view', 'RINV/2026/00001');
  await menuAtas(hal, 'Pelanggan', 'Faktur');
  await hal.locator('.o_data_row', { hasText: 'INV/2026/00002' }).locator('td.o_data_cell').nth(1).click();
  await tenang(hal);
  await pastikan(hal, '.o_form_view', ['LUNAS', 'Di-reverse pada', 'Jumlah Belum Dibayar Rp 0,00']);
});
