// Bab aplikasi/pembelian: PPw ke pemasok AC, konfirmasi, lalu barang datang kurang. Mulai dari titik simpan "awal".
import { alur, baru, isiBaris, muatUlang, pastikan, pilih, potret, simpanForm, tenang, tombol } from './pustaka.mjs';
import { diModal, isiSel, sebagai, status, tekan, tekanModal } from './bantu-app.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'bayu', 'Pembelian');
  await baru(hal);
  await pilih(hal, 'partner_id', 'PT Dingin Makmur');
  await isiBaris(hal, 'Tambahkan produk', [['AC Split', 6]], 'product_qty');
  await simpanForm(hal);
  await pastikan(hal, '.o_form_view', ['P00004', '19.200.000,00', '2.112.000,00', '21.312.000,00']);
  await tombol(hal, 'Kirim PPw').click();
  await diModal(hal, 'Kirim').waitFor();
  await tenang(hal);
  await potret(hal, 'pembelian-app/01-kirim-ppw', { tanda: [[hal.locator('.modal div[name=partner_ids]').first(), 'kanan'], [diModal(hal, 'Kirim'), 'atas']] });
  await tekanModal(hal, 'Kirim');
  await muatUlang(hal);
  await status(hal, 'PPw Dikirim');
  await potret(hal, 'pembelian-app/02-ppw-dikirim', { tanda: [[hal.locator('div[name=partner_ref]').first(), 'kanan'], [tombol(hal, 'Konfirmasi Order'), 'bawah'], ['.o_statusbar_status']] });
  await tekan(hal, 'Konfirmasi Order');
  await status(hal, 'Order Pembelian');
  await tombol(hal, 'Terima').click();
  await tombol(hal, 'Validasi').waitFor();
  await tenang(hal);
  await isiSel(hal, 0, 'quantity', 4);
  await tombol(hal, 'Validasi').click();
  await diModal(hal, 'Buat Backorder').waitFor();
  await tenang(hal);
  await potret(hal, 'pembelian-app/03-backorder', { tanda: [[diModal(hal, 'Buat Backorder'), 'bawah'], [diModal(hal, 'Tidak Backorder'), 'bawah']] });
  await tekanModal(hal, 'Buat Backorder');
  await hal.locator('.breadcrumb-item a', { hasText: 'P00004' }).first().click();
  await tenang(hal);
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', ['Setengah Diterima']);
  await potret(hal, 'pembelian-app/04-sebagian', { tanda: [[hal.getByRole('button', { name: /Penerimaan/ }).first(), 'kanan'], [hal.locator('[name=receipt_status]').first(), 'kiri'], [hal.locator('.o_data_row [name=qty_received]').first(), 'kanan']] });
});
