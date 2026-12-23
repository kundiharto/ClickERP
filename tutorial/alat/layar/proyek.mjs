// Bab Proyek dan tugas: proyek pemasangan cabang klinik dengan tahap dan tugas. Titik awal: awal.
import { alur, baru, menuKiri, pastikan, pilih, potret, simpanForm, tenang, menuAtas } from './pustaka.mjs';
import { bukaBaris, catat, formulir, jendela, klikTombol, sebagai, tanggal, tulis } from './bantu-kantor.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'ratna');
  await menuKiri(hal, 'Proyek');
  await baru(hal);
  await jendela(hal).locator('div[name=name] input, div[name=name] textarea').first().fill('AC cabang klinik');
  await pilih(hal, 'partner_id', 'PT Klinik Sehat', 'PT Klinik Sehat Bersama');
  await potret(hal, 'proyek/01-proyek', { tanda: [[jendela(hal).locator('div[name=name]').first(), 'dalam'], [jendela(hal).locator('div[name=partner_id]').first(), 'dalam'], [jendela(hal).getByRole('button', { name: 'Buat project' }), 'bawah']] });
  await klikTombol(hal, 'Buat project', jendela(hal));
  await catat(hal, 'KOSONG', '.o_action_manager', 500);
  for (const tahap of ['Persiapan', 'Pengerjaan', 'Selesai']) {
    const isian = hal.locator('.o_column_quick_create input').first();
    if (!await isian.isVisible().catch(() => false)) await hal.locator('.o_column_quick_create').getByText(/Tahap|Kolom|Stage/).first().click();
    await isian.fill(tahap);
    await hal.keyboard.press('Enter');
    await tenang(hal);
  }
  await hal.keyboard.press('Escape');
  await tenang(hal);
  for (const tugas of ['Ukur ruangan', 'Siapkan 8 unit AC', 'Pasang unit lantai 1']) {
    await baru(hal);
    const kotak = hal.locator('.o_kanban_quick_create');
    await kotak.locator('div[name=display_name] input, div[name=display_name] textarea, div[name=name] input').first().fill(tugas);
    await kotak.getByRole('button', { name: /Tambah|Simpan/ }).first().click();
    await tenang(hal);
    await hal.keyboard.press('Escape');
    await tenang(hal);
  }
  await catat(hal, 'PAPAN', '.o_action_manager', 600);
  await bukaBaris(hal, 'Ukur ruangan');
  await pilih(hal, 'user_ids', 'Fajar');
  await tanggal(hal, formulir(hal), 'date_deadline', '08/01/2027 17:00:00');
  await simpanForm(hal);
  await catat(hal, 'TUGAS', '.o_form_view', 1200);
  await potret(hal, 'proyek/02-tugas', { tanda: [[hal.locator('div[name=user_ids]').first(), 'dalam'], [hal.locator('[name=date_deadline]').first(), 'kanan'], [hal.locator('div[name=stage_id]').first(), 'bawah']] });
  await hal.locator('.o_statusbar_status button:visible', { hasText: 'Pengerjaan' }).first().click();
  await tenang(hal);
  await hal.goBack();
  await tenang(hal);
  await pastikan(hal, '.o_kanban_view', ['Persiapan', 'Pengerjaan', 'Ukur ruangan']);
  await potret(hal, 'proyek/03-papan', {});
  await sebagai(hal, 'fajar');
  await menuKiri(hal, 'Proyek');
  await menuAtas(hal, 'Tugas');
  await catat(hal, 'TUGAS FAJAR', 'body', 700);
  await bukaBaris(hal, 'AC cabang klinik').catch((e) => console.log(String(e).slice(0, 90)));
  await bukaBaris(hal, 'Ukur ruangan').catch((e) => console.log(String(e).slice(0, 90)));
  await formulir(hal).getByText('Dalam Proses').first().click();
  await tenang(hal);
  await catat(hal, 'STATUS', '.o-dropdown--menu, .o_popover', 300);
});
