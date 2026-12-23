// Bab aplikasi/shop-floor: Agus menyiapkan order, Ratna mengerjakannya di Shop Floor. Mulai dari "awal".
// Akun Agus (Supervisor Produksi) macet setelah Mulai, jadi bagian itu dijalankan sebagai Ratna.
import { alur, menuAtas, pastikan, potret } from './pustaka.mjs';
import { orderProduksi, sebagai, tenang } from './bantu-app.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'agus', 'Manufaktur');
  await orderProduksi(hal, 2);
  await sebagai(hal, 'ratna', 'Manufaktur');
  await menuAtas(hal, 'Operasi', 'Shop Floor');
  const layar = hal.locator('.sf_root');
  const jendela = layar.locator('.sf_dialog');
  await jendela.locator('label', { hasText: 'Meja Rakit' }).click();
  await jendela.getByText('Konfirmasi').click();
  await tenang(hal);
  await layar.locator('.sf_ops_edit').click();
  await jendela.locator('label', { hasText: 'Ratna Wijaya' }).click();
  await jendela.getByText('Selesai').click();
  await layar.locator('.sf_op', { hasText: 'Ratna' }).click();
  await layar.locator('.sf_tab', { hasText: 'Meja Rakit' }).click();
  await tenang(hal);
  const kartu = layar.locator('.sf_wo');
  const mulai = kartu.getByRole('button', { name: 'Mulai' });
  await potret(hal, 'shop-floor/01-kartu', { tanda: [[layar.locator('.sf_tab', { hasText: 'Meja Rakit' }), 'bawah'], [layar.locator('.sf_op').first(), 'bawah'], [mulai, 'kanan']] });
  await mulai.click();
  await kartu.getByRole('button', { name: 'Jeda' }).waitFor();
  await tenang(hal);
  await kartu.locator('.sf_step').first().click();
  await jendela.getByText('Validasi').waitFor();
  await tenang(hal);
  await potret(hal, 'shop-floor/02-langkah', { tanda: [[jendela.getByText('Validasi'), 'bawah']] });
  await jendela.getByText('Validasi').click();
  await tenang(hal);
  await kartu.locator('.sf_qty').fill('2');
  await hal.keyboard.press('Tab');
  await tenang(hal);
  await potret(hal, 'shop-floor/03-berjalan', { tanda: [[kartu.getByRole('button', { name: 'Jeda' }), 'kanan'], [kartu.locator('.sf_step').first(), 'kanan'], [kartu.locator('.sf_qty'), 'bawah'], [kartu.getByText('Tandai Selesai'), 'bawah']] });
  await kartu.getByText('Tandai Selesai').click();
  await layar.getByText('Tidak ada work order di Meja Rakit').waitFor();
  await layar.locator('.sf_tab', { hasText: 'Ringkasan' }).click();
  await tenang(hal);
  await hal.waitForTimeout(4500); // pesan singkat di pojok menghilang dulu
  await pastikan(hal, '.sf_root', ['WH/MO/00002', 'Siap Ditutup']);
  await potret(hal, 'shop-floor/04-tutup', { tanda: [[layar.getByText('Tutup Produksi'), 'bawah']] });
  await layar.getByText('Tutup Produksi').click();
  await layar.getByText('ditutup').first().waitFor();
});
