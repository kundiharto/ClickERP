// Bab Absensi dan cuti: jatah cuti 2027, cuti Fajar, dan absen masuk. Titik awal: awal.
import { alur, baru, menuAtas, menuKiri, pastikan, pilih, potret, simpanForm, tenang } from './pustaka.mjs';
import { catat, formulir, hapusSaringan, jendela, klikTombol, rentang, sebagai, tanggal, tulis } from './bantu-kantor.mjs';
const ABSEN = '.o_menu_systray button:has([aria-label="Kehadiran"])';

await alur(async (hal) => {
  await sebagai(hal, 'fajar');
  await hal.locator(ABSEN).click();
  await tenang(hal);
  const masukKerja = hal.locator('.o-dropdown--menu').getByRole('button', { name: /Check in/ });
  await potret(hal, 'absensi-dan-cuti/01-masuk', { tanda: [[ABSEN, 'bawah'], [masukKerja, 'kanan']] });
  await masukKerja.click();
  await tenang(hal);
  await hal.waitForTimeout(2000);
  if (!(await hal.locator('.o-dropdown--menu').isVisible())) await hal.locator(ABSEN).click();
  await tenang(hal);
  await catat(hal, 'ABSEN', '.o-dropdown--menu', 400);
  await sebagai(hal, 'nina');
  await menuKiri(hal, 'Absensi');
  await menuAtas(hal, 'Manajemen', 'Dashboard');
  await baru(hal);
  await catat(hal, 'ABSEN BARU', '.modal, .o_form_view', 500);
  await pilih(hal, 'employee_id', 'Fajar');
  await rentang(hal, formulir(hal), 'check_in', '21/12/2026 08:00:00', '21/12/2026 17:00:00', '17.00');
  await simpanForm(hal);
  await catat(hal, 'ABSEN JADI', '.o_form_view', 500);
  await potret(hal, 'absensi-dan-cuti/02-catat', { tanda: [[hal.locator('div[name=employee_id]').first(), 'dalam'], [formulir(hal).locator('[name=check_in]').first(), 'kanan']] });

  await menuKiri(hal, 'Cuti');
  await menuAtas(hal, 'Manajemen', 'Alokasi');
  await klikTombol(hal, 'Alokasi Kelompok Baru');
  await tanggal(hal, jendela(hal), 'date_from', '01/01/2027');
  await tanggal(hal, jendela(hal), 'date_to', '31/12/2027');
  await jendela(hal).locator('div[name=work_entry_type_id] input').first().click();
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'Legal leave employee' }).first().click();
  await tenang(hal);
  await tulis(hal, 'duration', '12', jendela(hal));
  await potret(hal, 'absensi-dan-cuti/03-jatah', { tanda: [[jendela(hal).locator('[name=date_from]').first(), 'dalam'], [jendela(hal).locator('div[name=work_entry_type_id]').first(), 'dalam'], [jendela(hal).locator('div[name=duration]').first(), 'dalam'], [jendela(hal).getByRole('button', { name: 'Alokasikan Cuti' }), 'bawah']] });
  await klikTombol(hal, 'Alokasikan Cuti', jendela(hal));
  await jendela(hal).waitFor({ state: 'hidden' });
  await hapusSaringan(hal);
  await catat(hal, 'ALOKASI', '.o_action_manager', 900);

  await menuAtas(hal, 'Manajemen', 'Cuti');
  await baru(hal);
  await pilih(hal, 'employee_id', 'Fajar');
  await rentang(hal, formulir(hal), 'request_date_from', '11/01/2027', '12/01/2027', '12 Jan');
  await hal.locator('div[name=work_entry_type_id] input').first().click();
  await tenang(hal);
  await catat(hal, 'TIPE', '.o-autocomplete--dropdown-menu', 500);
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'Legal leave employee' }).first().click();
  await tenang(hal);
  await tulis(hal, 'name', 'Acara keluarga');
  await simpanForm(hal);
  await catat(hal, 'CUTI', '.o_form_view', 700);
  await potret(hal, 'absensi-dan-cuti/04-cuti', { tanda: [[hal.locator('div[name=employee_id]').first(), 'dalam'], [hal.locator('[name=request_date_from]').first(), 'kanan'], [hal.locator('.o_statusbar_status button:visible', { hasText: 'Disetujui' }).first(), 'bawah']] });
  await menuAtas(hal, 'Overview');
  await catat(hal, 'OVERVIEW', '.o_action_manager', 500);
});
