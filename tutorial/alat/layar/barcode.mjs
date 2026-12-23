// Bab aplikasi/barcode: Wulan menerima barang dan menghitung stok dengan pindaian, Ratna menerapkan hitungannya. Mulai dari "awal".
import { alur, menuKiri, pastikan, potret } from './pustaka.mjs';
import { sebagai, tenang } from './bantu-app.mjs';

await alur(async (hal) => {
  let jawaban = '19';
  hal.on('dialog', (d) => d.accept(jawaban)); // jumlah terhitung, lalu persetujuan menerapkan
  const layar = hal.locator('.cbc_root');
  const isian = hal.locator('input[placeholder^="Pindai atau ketik"]');
  const pindai = async (kode, tunggu) => { // sama seperti mengetik kode lalu Enter; alat pemindai melakukan hal yang sama
    await isian.fill(kode);
    await hal.keyboard.press('Enter');
    await layar.getByText(tunggu).first().waitFor();
    await tenang(hal);
  };
  await sebagai(hal, 'wulan', 'Barcode');
  await potret(hal, 'barcode/01-utama', { tanda: [[layar.locator('.cbc_grid > *').first(), 'dalam'], [layar.getByText('Penyesuaian Inventaris'), 'kanan'], [isian, 'atas']] });
  await pindai('WH/IN/00003', 'PT Dingin Makmur Distribusi');
  for (let i = 1; i <= 3; i++) await pindai('2000000000015', `${i}.0 / 5.0`);
  await hal.waitForTimeout(2200);
  await potret(hal, 'barcode/02-pindai', { tanda: [[layar.getByText('3 / 5').first(), 'kiri'], [layar.locator('[data-icon=edit]').first(), 'kiri'], [layar.getByText('Validasi'), 'bawah']] });
  for (let i = 4; i <= 5; i++) await pindai('2000000000015', `${i}.0 / 5.0`);
  await layar.getByText('Validasi').click();
  await layar.getByText('Selesai', { exact: true }).waitFor();
  await tenang(hal);
  await pastikan(hal, '.cbc_root', ['WH/IN/00003', '5 / 5']);

  await menuKiri(hal, 'Barcode');
  await layar.getByText('Penyesuaian Inventaris').click();
  await tenang(hal);
  await pindai('2000000000053', 'terhitung 1.0');
  await hal.waitForTimeout(2200);
  await layar.getByText('[KPS-12] Kipas 12 Inci').click();
  await tenang(hal);
  await layar.getByText('Tampilkan jumlah sistem').click();
  await tenang(hal);
  await pastikan(hal, '.cbc_root', ['Kipas 12 Inci', '19']);
  await potret(hal, 'barcode/03-hitung', { tanda: [[layar.getByText('[KPS-12] Kipas 12 Inci'), 'kanan'], [layar.getByRole('button', { name: /jumlah sistem/ }), 'bawah']] });

  await sebagai(hal, 'ratna', 'Barcode');
  await layar.getByText('Penyesuaian Inventaris').click();
  await tenang(hal);
  const terapkan = layar.getByRole('button', { name: /Terapkan/ });
  await potret(hal, 'barcode/04-terapkan', { tanda: [[terapkan, 'bawah']] });
  await terapkan.click();
  await layar.getByText('Belum ada hitungan').waitFor();
});
