// Bab "Otomasi pemasaran": alur tindak lanjut penawaran dari templat, dicoba pada satu penawaran, lalu dimulai. Mulai dari "awal" (data 52).
import { alur, muatUlang, pastikan, simpanForm, tenang } from './pustaka.mjs';
import { bukaBaris, foto, kancing, sebagai, sepi, tekan } from './bantu-jual.mjs';

await alur(async (hal) => {
  const f = hal.locator('.o_form_view'), jendela = hal.locator('.modal').first();
  // Hanya penawaran yang sudah terkirim yang ikut kampanye. Server latihan tidak punya server email, jadi emailnya berhenti di antrean.
  await sebagai(hal, 'dimas', 'Penjualan');
  await bukaBaris(hal, 'S00001');
  await tekan(hal, 'Kirim');
  await jendela.waitFor();
  await tenang(hal);
  await jendela.locator('footer button.btn-primary').first().click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await sepi(hal);
  await pastikan(hal, '.o_form_view', ['Penawaran Terkirim']);
  await sebagai(hal, 'dimas', 'Otomasi Pemasaran');
  await hal.locator('.o_list_button_add, .o-kanban-button-new').first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await f.locator('[name=name] input, [name=name] textarea').first().fill('Tindak lanjut penawaran');
  await simpanForm(hal);
  await tekan(hal, 'Muat Templat');
  const templat = jendela.getByText('WhatsApp — Tindak Lanjut Penawaran lewat WhatsApp');
  await templat.click();
  await sepi(hal);
  await tenang(hal);
  await foto(hal, 'otomasi-pemasaran/01-templat', { tanda: [[templat, 'kanan'], [kancing(hal, 'Gunakan Templat Ini', '.modal'), 'atas']] });
  await kancing(hal, 'Gunakan Templat Ini', '.modal').click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await sepi(hal);
  await tekan(hal, 'Alur Kerja');
  await hal.setViewportSize({ width: 1560, height: 800 });
  await hal.getByText('Jadwalkan telepon').first().waitFor();
  await sepi(hal);
  await hal.waitForTimeout(1500);
  await foto(hal, 'otomasi-pemasaran/02-alur', { potong: { x: 76, y: 55, width: 1484, height: 400 }, tanda: ['Tunggu 2 hari', 'Tanyakan penawaran', 'Dibalas dalam 3 hari?', 'Jadwalkan telepon'].map((t) => [hal.getByText(t).first(), 'atas']) });
  await hal.setViewportSize({ width: 1280, height: 800 });
  await hal.getByText('Formulir Kampanye').first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);

  // Dicoba pada satu penawaran
  await tekan(hal, 'Tes');
  await jendela.locator('input').last().click();
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'S00001' }).first().click();
  await tenang(hal);
  await kancing(hal, 'Luncurkan', '.modal').click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await sepi(hal);
  for (let i = 0; i < 2; i++) {
    await kancing(hal, 'Jalankan').click();
    await sepi(hal);
    await hal.waitForTimeout(1200);
    await tenang(hal);
  }
  await muatUlang(hal);
  console.log((await f.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  await pastikan(hal, '.o_form_view', ['S00001', 'Tanyakan penawaran']);
  await foto(hal, 'otomasi-pemasaran/03-uji', { potong: { x: 0, y: 0, width: 1280, height: 600 }, tanda: [[f.locator('.o_data_row').filter({ hasText: 'Tanyakan penawaran' }).first(), 'bawah']] });

  await sebagai(hal, 'dimas', 'Otomasi Pemasaran');
  await hal.locator('.o_data_row, .o_kanban_record').filter({ hasText: 'Tindak lanjut penawaran' }).first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await tekan(hal, 'Mulai');
  await sepi(hal);
  if (await jendela.isVisible()) await kancing(hal, 'Ok', '.modal').click();
  await sepi(hal);
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', ['Berjalan', 'Hentikan', 'Uji Coba']);
  await foto(hal, 'otomasi-pemasaran/04-berjalan', { tanda: [[f.locator('.alert:visible').first(), 'dalam'], [kancing(hal, 'Aktifkan Kirim WhatsApp').or(kancing(hal, 'Hentikan')).first(), 'bawah'], [f.locator('[name=wa_state]').first(), 'kanan']] });
});
