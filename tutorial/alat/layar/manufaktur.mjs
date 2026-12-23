// Bab aplikasi/manufaktur: Ratna melihat biaya BoM, Agus merakit sebagian lalu membongkar satu unit. Mulai dari "awal".
import { alur, baru, menuAtas, menuKiri, pastikan, pilih, potret, simpanForm, tombol } from './pustaka.mjs';
import { bukaBaris, diModal, isiKolom, orderProduksi, sebagai, status, tekan, tekanModal, tenang } from './bantu-app.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'ratna', 'Manufaktur');
  await menuAtas(hal, 'Produk', 'Daftar Kebutuhan Material (BOM)');
  await bukaBaris(hal, 'SK-200');
  await hal.getByRole('button', { name: /Gambaran Umum BoM/ }).first().click();
  await hal.getByText('Biaya Satuan').first().waitFor();
  await tenang(hal);
  await pastikan(hal, '.o_action_manager', ['Rp 1.350.000,00', 'Rp 450.000,00']);
  await potret(hal, 'manufaktur/01-biaya-bom', { tanda: [[hal.locator('tfoot tr, tr').filter({ hasText: 'Biaya Satuan' }).last()]] });

  await sebagai(hal, 'agus', 'Manufaktur');
  await orderProduksi(hal, 5);
  await tekan(hal, 'Mulai');
  await status(hal, 'Dalam Proses');
  await isiKolom(hal, 'qty_producing', 3);
  await simpanForm(hal);
  await potret(hal, 'manufaktur/02-sebagian', { tanda: [[hal.locator('[name=qty_producing]').first(), 'atas'], [tombol(hal, 'Selesaikan Produksi'), 'bawah']] });
  await tombol(hal, 'Selesaikan Produksi').click();
  await diModal(hal, 'Buat Backorder').waitFor();
  await tenang(hal);
  await potret(hal, 'manufaktur/03-backorder', { tanda: [[diModal(hal, 'Buat Backorder'), 'bawah'], [diModal(hal, 'Tutup Produksi'), 'bawah']] });
  await tekanModal(hal, 'Buat Backorder');
  await pastikan(hal, '.o_form_view', ['WH/MO/00002-002', '2,00']);

  await menuKiri(hal, 'Manufaktur');
  await menuAtas(hal, 'Operasi', 'Order Pembongkaran');
  await baru(hal);
  await pilih(hal, 'product_id', 'SK-200', 'Pembersih Udara');
  await isiKolom(hal, 'product_qty', 1);
  await potret(hal, 'manufaktur/04-bongkar', { tanda: [[hal.locator('div[name=product_id]').first(), 'kanan'], [hal.locator('div[name=product_qty]').first(), 'kanan'], [tombol(hal, 'Bongkar'), 'kanan']] });
  await tombol(hal, 'Bongkar').click();
  await tenang(hal);
  await status(hal, 'Selesai');
});
