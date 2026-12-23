// Bab Perekrutan: membuka lowongan Teknisi AC sampai Sari Melati menjadi karyawan. Titik awal: awal.
import { alur, baru, menuKiri, pastikan, pilih, potret, simpanForm, tenang, tombol } from './pustaka.mjs';
import { catat, sebagai, tab, tulis } from './bantu-kantor.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'nina');
  await menuKiri(hal, 'Perekrutan');
  await baru(hal);
  await tulis(hal, 'name', 'Teknisi AC');
  await pilih(hal, 'department_id', 'Layanan');
  await pilih(hal, 'interviewer_ids', 'Fajar');
  await simpanForm(hal);
  const lamaran = hal.locator('.oe_stat_button').filter({ hasText: 'Lamaran' }).first();
  await potret(hal, 'perekrutan/01-lowongan', { tanda: [[hal.locator('div[name=name]').first(), 'dalam'], [hal.locator('div[name=department_id]').first(), 'dalam'], [hal.locator('div[name=interviewer_ids]').first(), 'dalam'], [lamaran, 'bawah']] });
  await lamaran.click();
  await tenang(hal);
  for (const [nama, surel, telp] of [['Doni Kusuma', 'doni@pelamar.example.com', '+62 812 5550 0712'], ['Sari Melati', 'sari@pelamar.example.com', '+62 812 5550 0711']]) {
    await baru(hal);
    await tulis(hal, 'partner_name', nama);
    await tulis(hal, 'email_from', surel);
    await tulis(hal, 'partner_phone', telp);
    await simpanForm(hal);
    if (nama.startsWith('Sari')) {
      await hal.locator('div[name=priority] a, div[name=priority] button').nth(2).click();
      await hal.locator('.o_statusbar_status button:visible', { hasText: 'Wawancara Pertama' }).first().click();
      await tenang(hal);
      await simpanForm(hal).catch(() => {});
      await potret(hal, 'perekrutan/02-pelamar', { tanda: [[hal.locator('.o_statusbar_status button:visible', { hasText: 'Wawancara Pertama' }).first(), 'bawah'], [hal.locator('div[name=priority]').first(), 'kanan'], [tombol(hal, 'Tolak'), 'bawah']] });
    }
    await hal.locator('.breadcrumb a, .o_breadcrumb a').getByText('Lamaran').first().click();
    await tenang(hal);
  }
  await pastikan(hal, '.o_kanban_view', ['Sari Melati', 'Doni Kusuma']);
  await potret(hal, 'perekrutan/03-papan');
  await hal.locator('.o_kanban_record').filter({ hasText: 'Doni' }).first().click();
  await tenang(hal);
  await tombol(hal, 'Tolak').click();
  await hal.locator('.modal').waitFor();
  await tenang(hal);
  await catat(hal, 'TOLAK', '.modal', 700);
  await hal.keyboard.press('Escape');
  await tenang(hal);
  await hal.locator('.breadcrumb a, .o_breadcrumb a').getByText('Lamaran').first().click();
  await tenang(hal);
  await hal.locator('.o_kanban_record').filter({ hasText: 'Sari' }).first().click();
  await tenang(hal);
  await hal.locator('.o_statusbar_status button:visible', { hasText: 'Kontrak Ditandatangani' }).first().click();
  await tenang(hal);
  await tombol(hal, 'Buat Karyawan').click();
  await tenang(hal);
  await tulis(hal, 'work_email', 'sari@sejukkarya.example.com');
  await simpanForm(hal);
  await tab(hal, 'Kerja');
  await catat(hal, 'KERJA', '.o_form_view .tab-pane.active', 500);
  await pastikan(hal, '.o_form_view', ['Pelamar']);
  await potret(hal, 'perekrutan/04-karyawan', { tanda: [[hal.locator('div[name=work_email]').first(), 'dalam'], [hal.locator('.o_form_view .tab-pane.active div[name=job_id]').first(), 'dalam']] });
});
