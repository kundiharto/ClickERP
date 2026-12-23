// Bab aplikasi/inventaris: mengirim, menghitung fisik, membuang barang rusak, dan laporan stok. Mulai dari "awal".
import { alur, baru, menuAtas, pastikan, pilih, potret, tombol } from './pustaka.mjs';
import { bukaBaris, isiKolom, sebagai, status, tekan, tenang } from './bantu-app.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'wulan', 'Inventaris');
  await potret(hal, 'inventaris/01-ringkasan', { tanda: [[hal.getByRole('button', { name: /Untuk Diterima/ }), 'kanan'], [hal.getByRole('button', { name: /Untuk Dikirim/ }), 'kanan']] });
  await hal.getByRole('button', { name: /Untuk Diterima/ }).click();
  await tenang(hal);
  await bukaBaris(hal, 'WH/IN/00003');
  await tekan(hal, 'Validasi');
  await status(hal, 'Selesai');
  await menuAtas(hal, 'Operasi', 'Pengiriman');
  await bukaBaris(hal, 'WH/OUT/00002');
  await pastikan(hal, '.o_form_view', ['CV Kopi Sudut Kota', 'S00003']);
  await tekan(hal, 'Validasi');
  await status(hal, 'Selesai');

  await menuAtas(hal, 'Operasi', 'Inventaris Fisik');
  await hal.locator('.o_facet_remove').first().click(); // saringan bawaan "Perhitungan Saya" menyembunyikan stok yang belum ditugaskan
  await tenang(hal);
  const baris = hal.locator('.o_data_row', { hasText: 'Filter HEPA' });
  await baris.locator('td[name=inventory_quantity]').click();
  await hal.locator('td[name=inventory_quantity] input').first().fill('18');
  await hal.getByRole('button', { name: 'Simpan', exact: true }).first().click();
  await tenang(hal);
  await pastikan(hal, '.o_data_row:has-text("Filter HEPA")', ['20,00', '18,00', '-2,00']);
  await potret(hal, 'inventaris/02-hitung', { tanda: [[baris.locator('td[name=inventory_quantity]'), 'kiri'], [baris.locator('td[name=inventory_diff_quantity]'), 'atas'], [baris.getByText('Terapkan', { exact: true }), 'kanan']] });
  await baris.getByText('Terapkan', { exact: true }).click();
  await tenang(hal);
  await pastikan(hal, '.o_data_row:has-text("Filter HEPA")', '18,00');

  await menuAtas(hal, 'Operasi', 'Pembuangan');
  await baru(hal);
  await pilih(hal, 'product_id', 'Kipas');
  await isiKolom(hal, 'quantity', 1);
  await hal.locator('div[name=scrap_reason_tag_ids] input').first().fill('Rusak');
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'Buat' }).first().click();
  await tenang(hal);
  await potret(hal, 'inventaris/03-buang', { tanda: [[hal.locator('div[name=product_id]').first(), 'kanan'], [hal.locator('div[name=quantity]').first(), 'kanan'], [tombol(hal, 'Konfirmasi'), 'kanan']] });
  await tombol(hal, 'Konfirmasi').click();
  await tenang(hal);
  await status(hal, 'Selesai');

  await sebagai(hal, 'ratna', 'Inventaris');
  await menuAtas(hal, 'Laporan', 'Stok');
  for (const [p, n] of [['AC Split', '7,00'], ['Filter HEPA', '18,00'], ['Kipas', '19,00'], ['Pembersih Udara', '2,00']]) await pastikan(hal, `.o_data_row:has-text("${p}")`, n);
  await hal.locator('.o_search_panel_sidebar button, .o_search_panel button').first().click(); // panel kategori diciutkan supaya nama barang terbaca
  await tenang(hal);
  await potret(hal, 'inventaris/04-stok', {});
});
