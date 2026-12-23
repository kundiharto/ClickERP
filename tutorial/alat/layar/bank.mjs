// Bab aplikasi/bank: Maya mengimpor mutasi contoh, merekonsiliasi otomatis, lalu mencatat biaya bank. Mulai dari "awal".
import { fileURLToPath } from 'node:url';
import { alur, pastikan, potret } from './pustaka.mjs';
import { diModal, menuLagi, sebagai, tekanModal, tenang } from './bantu-app.mjs';

const BERKAS = fileURLToPath(new URL('../../public/berkas/mutasi-bank-contoh.csv', import.meta.url));

await alur(async (hal) => {
  await sebagai(hal, 'maya', 'Keuangan & Akuntansi');
  await menuLagi(hal, 'Akuntansi', 'Impor Mutasi Bank');
  await hal.locator('.modal input[type=file]').setInputFiles(BERKAS);
  await hal.waitForFunction(() => [...document.querySelectorAll('.modal input')].some((i) => i.type !== 'file' && i.value.includes('mutasi-bank')));
  await tenang(hal);
  await potret(hal, 'bank/01-impor', { tanda: [[hal.locator('.modal [name=journal_id]').first(), 'bawah'], [hal.locator('.modal [name=file], .modal [name=data], .modal .o_field_binary').first(), 'kanan'], [diModal(hal, 'Uji'), 'atas'], [diModal(hal, 'Impor'), 'atas']] });
  await diModal(hal, 'Uji').click();
  await tenang(hal);
  await pastikan(hal, '.modal', ['Baris terbaca: 3', 'Duplikat (akan dilewati): 0']);
  await tekanModal(hal, 'Impor');

  await menuLagi(hal, 'Akuntansi', 'Rekonsiliasi');
  await pastikan(hal, '.clickerp_bm', ['BIAYA ADMINISTRASI BANK', '3 untuk direkonsiliasi']);
  await potret(hal, 'bank/02-daftar', { tanda: [[hal.getByRole('button', { name: 'Rekonsiliasi otomatis' }), 'bawah'], [hal.locator('.clickerp_bm_table tbody tr').last().getByRole('button', { name: 'Rekonsiliasi' }), 'kiri']] });
  await hal.getByRole('button', { name: 'Rekonsiliasi otomatis' }).click();
  await hal.getByText('Pratinjau rekonsiliasi otomatis').waitFor();
  await tenang(hal);
  console.log((await hal.locator('.clickerp_bm').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1200));
  const jalankan = hal.getByRole('button', { name: /^Rekonsiliasi \d+ transaksi$/ });
  await potret(hal, 'bank/03-pratinjau', { tanda: [[hal.locator('.clickerp_bm .clickerp_item').first(), 'dalam'], [jalankan, 'bawah']] });
  await jalankan.click();
  await tenang(hal);
  console.log((await hal.locator('.clickerp_bm').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  await hal.locator('.clickerp_bm_table tr', { hasText: 'BIAYA ADMINISTRASI' }).getByRole('button', { name: 'Rekonsiliasi' }).click();
  await hal.getByPlaceholder('kode atau nama akun').fill('Administrasi Bank');
  await hal.locator('.clickerp_dd_item', { hasText: '65110020' }).click();
  await tenang(hal);
  await potret(hal, 'bank/04-biaya', { tanda: [[hal.getByPlaceholder('kode atau nama akun'), 'atas'], [hal.locator('.clickerp_panel').getByRole('button', { name: 'Validasi' }), 'bawah']] });
  await hal.locator('.clickerp_panel').getByRole('button', { name: 'Validasi' }).click();
  await tenang(hal);
  await pastikan(hal, '.clickerp_bm', 'Semua transaksi sudah direkonsiliasi');

  // Bukti untuk tabel masalah: berkas yang sama tidak masuk dua kali.
  await menuLagi(hal, 'Akuntansi', 'Impor Mutasi Bank');
  await hal.locator('.modal input[type=file]').setInputFiles(BERKAS);
  await hal.waitForFunction(() => [...document.querySelectorAll('.modal input')].some((i) => i.type !== 'file' && i.value.includes('mutasi-bank')));
  await tenang(hal);
  await diModal(hal, 'Uji').click();
  await tenang(hal);
  await pastikan(hal, '.modal', 'Duplikat (akan dilewati): 3');
});
