// Bab aplikasi/kurs: Ratna mengambil kurs dari Bank Indonesia (butuh internet) dan melihat riwayatnya. Mulai dari "awal".
import { alur, menuKiri, pastikan, potret, tombol } from './pustaka.mjs';
import { menuLagi, sebagai, tenang } from './bantu-app.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'ratna', 'Keuangan & Akuntansi');
  await menuLagi(hal, 'Konfigurasi', 'Kurs Otomatis');
  await tenang(hal);
  await potret(hal, 'kurs/01-awal', { tanda: [[hal.locator('div[name=enabled]').first(), 'kanan'], [hal.locator('div[name=source]').first(), 'dalam'], [tombol(hal, 'Ambil Sekarang'), 'bawah']] });
  await tombol(hal, 'Ambil Sekarang').click();
  await hal.locator('.o_notification').first().waitFor({ timeout: 60000 });
  console.log('pesan:', await hal.locator('.o_notification').first().innerText());
  await tenang(hal);
  await pastikan(hal, '.o_form_view', ['Berjalan', 'Bank Indonesia', 'USD']);
  await hal.locator('.o_notification_close').first().click().catch(() => {});
  await tenang(hal);
  await potret(hal, 'kurs/02-berjalan', { tanda: [[hal.locator('[name=state] .badge, .o_field_badge[name=state]').first(), 'bawah'], [hal.locator('div[name=latest_rate_ids] .o_data_row').first(), 'dalam']] });
  await tombol(hal, 'Riwayat Kurs').click();
  await tenang(hal);
  console.log('riwayat:', (await hal.locator('.o_data_row').allInnerTexts()).slice(0, 3), await hal.locator('.o_data_row').count());
  await potret(hal, 'kurs/03-riwayat');
});
