// Bab Helpdesk: target waktu, formulir untuk pelanggan, tiket masuk, dan penanganannya. Titik awal: awal.
import { alur, baru, menuAtas, menuKiri, muatUlang, pilih, potret, simpanForm, tenang } from './pustaka.mjs';
import { bukaBaris, catat, formulir, hapusSaringan, klikTombol, sebagai, tab } from './bantu-kantor.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'ratna');
  await menuKiri(hal, 'Helpdesk');
  await menuAtas(hal, 'Konfigurasi', 'Kebijakan SLA');
  await baru(hal);
  const baris = hal.locator('.o_selected_row').first();
  const isiSel = async (kolom, nilai, pilihan) => {
    await baris.locator(`[name=${kolom}] input`).first().click();
    await baris.locator(`[name=${kolom}] input`).first().fill(nilai);
    await tenang(hal);
    if (pilihan) await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: pilihan }).first().click();
    await tenang(hal);
  };
  await isiSel('name', 'Ditangani dalam 4 jam');
  await isiSel('team_id', 'Dukungan', 'Dukungan Pelanggan');
  await isiSel('stage_id', 'Sedang', 'Sedang Dikerjakan');
  await isiSel('time_hours', '4');
  await hal.locator('.o_list_button_save:visible').first().click();
  await tenang(hal);
  await catat(hal, 'KEBIJAKAN', '.o_list_view', 300);
  await potret(hal, 'helpdesk/01-sla', { tanda: [[hal.locator('.o_data_row [name=stage_id]').first(), 'bawah'], [hal.locator('.o_data_row [name=time_hours]').first(), 'bawah']] });
  await menuAtas(hal, 'Konfigurasi', 'Tim Helpdesk');
  await hal.locator('.o_control_panel').getByText('Tim Helpdesk', { exact: true }).first().waitFor();
  await hal.locator('.o_data_row').getByText('Dukungan Pelanggan').first().click();
  await tenang(hal);
  await catat(hal, 'TIM', '.o_form_view', 900);
  await tab(hal, 'Fitur');
  await catat(hal, 'FITUR', '.o_form_view .tab-pane.active', 500);

  const asal = new URL(hal.url()).origin;
  const buka = await hal.goto(`${asal}/helpdesk/1`);
  console.log('FORMULIR', buka.status());
  if (buka.status() === 200) {
    await hal.locator('[name=customer_name]').fill('Laras Anggraini');
    await hal.locator('[name=email]').fill('laras@kliniksehat.example.com');
    await hal.locator('[name=subject]').fill('Air menetes dari AC ruang periksa');
    await hal.locator('[name=description]').fill('Sejak pagi air menetes ke lantai. Mohon segera diperiksa.');
    await potret(hal, 'helpdesk/02-formulir', { tanda: [[hal.getByRole('button', { name: 'Kirim' }), 'kanan']] });
    await hal.getByRole('button', { name: 'Kirim' }).click();
    await hal.waitForLoadState();
    await catat(hal, 'TERIMA', 'body', 200);
  }
  await hal.goto(`${asal}/odoo`);
  await tenang(hal);
  await sebagai(hal, 'fajar');
  await menuKiri(hal, 'Helpdesk');
  await menuAtas(hal, 'Tiket', 'Semua Tiket');
  await hapusSaringan(hal);
  await catat(hal, 'DAFTAR', '.o_action_manager', 500);
  await bukaBaris(hal, 'Air menetes');
  const TAHAP = hal.locator('.o_statusbar_status button:visible').first();
  await catat(hal, 'TIKET', '.o_form_view', 1300);
  await pilih(hal, 'user_id', 'Fajar');
  await simpanForm(hal);
  await muatUlang(hal);
  await tab(hal, 'SLA');
  await potret(hal, 'helpdesk/03-tiket', { tanda: [[hal.locator('div[name=user_id]').first(), 'dalam'], [TAHAP, 'bawah']] });
  await TAHAP.click();
  await hal.locator('.o-dropdown--menu, .o_popover').getByText('Sedang Dikerjakan').first().click();
  await tenang(hal);
  await simpanForm(hal);
  await catat(hal, 'SLA', '.o_form_view .tab-pane.active', 400);
  await klikTombol(hal, 'Kirim pesan');
  const isian = hal.locator('.o-mail-Composer textarea, .o-mail-Composer [contenteditable=true]').first();
  await isian.fill('Selamat siang Bu Laras. Teknisi kami datang besok pukul 09.00.');
  await catat(hal, 'BALAS', '.o-mail-Composer', 300);
  await isian.scrollIntoViewIfNeeded();
  await potret(hal, 'helpdesk/04-balasan', { tanda: [[hal.locator('.o-mail-Composer').first(), 'dalam']] });
});
