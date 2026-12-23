// Studi kasus 8: Maya membaca laporan. Hanya membaca, jadi boleh diulang tanpa memulihkan titik simpan.
import { alur, ciutkanSidebar, masuk, menuAtas, menuKiri, pastikan, potret, tenang } from './pustaka.mjs';

await alur(async (hal) => {
  await masuk(hal, 'maya');
  await ciutkanSidebar(hal);
  await menuKiri(hal, 'Keuangan & Akuntansi');
  const baris = (teks) => hal.locator('.o_action_manager tr').filter({ has: hal.getByText(teks, { exact: true }) }).first();
  for (const [menu, gambar, angka, tanda] of [
    ['Laba Rugi', '01-laba-rugi', ['40.750.000,00', '26.300.000,00', '14.450.000,00'], ['LABA KOTOR', 'LABA BERSIH']],
    ['Neraca', '02-neraca', ['48.125.500,00', '29.193.000,00', '14.450.000,00'], ['Aset Lancar Lainnya', 'Utang Usaha']],
    ['Umur Hutang', '03-umur-hutang', ['14.208.000,00', '14.985.000,00', '29.193.000,00'], ['Total']],
    ['Ringkasan Eksekutif', '04-ringkasan', ['29.193.000,00', '14.450.000,00', '1,43'], []],
  ]) {
    await menuAtas(hal, 'Laporan', menu);
    await hal.waitForFunction((a) => document.querySelector('.o_action_manager')?.innerText.includes(a), angka[0], { timeout: 20000 });
    await tenang(hal);
    await pastikan(hal, '.o_action_manager', angka);
    await potret(hal, `laporan/${gambar}`, { tanda: tanda.filter((t) => t !== 'Total').map((t) => [baris(t)]) });
  }
});
