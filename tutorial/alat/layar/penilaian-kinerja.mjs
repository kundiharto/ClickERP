// Bab Penilaian kinerja: sasaran Fajar, kampanye, umpan balik Fajar, lalu penilaian Ratna. Titik awal: awal.
import { alur, baru, menuAtas, menuKiri, pilih, potret, simpanForm, tenang, muatUlang } from './pustaka.mjs';
import { bukaBaris, catat, formulir, jendela, klikTombol, sebagai, tab, tanggal, tulis } from './bantu-kantor.mjs';

const isiEditor = async (hal, setelah, teks) => {
  const judul = formulir(hal).locator('.tab-pane.active .odoo-editor-editable').getByText(setelah, { exact: true }).first();
  await judul.click();
  await hal.keyboard.press('End');
  await hal.keyboard.press('Enter');
  await hal.keyboard.type(teks);
};

await alur(async (hal) => {
  await sebagai(hal, 'nina');
  await menuKiri(hal, 'Appraisal');
  await menuAtas(hal, 'Sasaran');
  await baru(hal);
  await tulis(hal, 'name', 'Pemasangan selesai tepat waktu');
  await pilih(hal, 'employee_id', 'Fajar');
  await tanggal(hal, formulir(hal), 'deadline', '31/03/2027');
  await hal.locator('div[name=progress] label', { hasText: '25%' }).first().click();
  await simpanForm(hal);
  await potret(hal, 'penilaian-kinerja/01-sasaran', { tanda: [[hal.locator('div[name=employee_id]').first(), 'dalam'], [hal.locator('div[name=progress]').first(), 'bawah'], [hal.locator('[name=deadline]').first(), 'kanan']] });

  await menuAtas(hal, 'Luncurkan Kampanye');
  await pilih(hal, 'employee_ids', 'Fajar');
  const tgl = await jendela(hal).locator('[name]').evaluateAll((e) => e.map((x) => x.getAttribute('name')));
  console.log('isian kampanye', tgl.join(','));
  await tanggal(hal, jendela(hal), tgl.find((x) => /date/.test(x)), '29/01/2027');
  await potret(hal, 'penilaian-kinerja/02-kampanye', { tanda: [[jendela(hal).locator('div[name=employee_ids]').first(), 'dalam'], [jendela(hal).getByRole('button', { name: 'Jadwalkan' }), 'bawah']] });
  await klikTombol(hal, 'Jadwalkan', jendela(hal));
  await bukaBaris(hal, 'Fajar');
  await klikTombol(hal, 'Konfirmasi');

  await sebagai(hal, 'fajar');
  await menuKiri(hal, 'Appraisal');
  await bukaBaris(hal, 'Fajar');
  await isiEditor(hal, 'Pekerjaan saya', 'Saya memasang 14 AC dan belajar merawat unit besar.');
  await isiEditor(hal, 'Masa depan saya', 'Saya ingin ikut pelatihan perawatan AC tingkat ahli.');
  await hal.locator('div[name=employee_feedback_published] input').first().click();
  await simpanForm(hal);
  await hal.evaluate(() => document.activeElement?.blur());
  await potret(hal, 'penilaian-kinerja/03-karyawan', { tanda: [[hal.locator('div[name=employee_feedback_published]').first(), 'kiri']] });

  await sebagai(hal, 'ratna');
  await menuKiri(hal, 'Appraisal');
  await bukaBaris(hal, 'Fajar');
  await catat(hal, 'RATNA', '.o_form_view', 900);
  await tab(hal, 'Umpan Balik Manajer');
  await catat(hal, 'MANAJER', '.o_form_view .tab-pane.active', 500);
  await isiEditor(hal, 'Umpan Balik', 'Pelanggan klinik puas dengan pemasangannya.');
  await isiEditor(hal, 'Perbaikan', 'Isi lembar kerja pada hari yang sama.');
  await hal.locator('div[name=manager_feedback_published] input').first().click();
  await pilih(hal, 'note_id', 'Melebihi', 'Melebihi ekspektasi');
  await simpanForm(hal);
  await klikTombol(hal, 'Tandai Selesai');
  await catat(hal, 'SELESAI', 'body', 900);
  await muatUlang(hal);
  await tab(hal, 'Umpan Balik Manajer');
  await potret(hal, 'penilaian-kinerja/04-selesai', { tanda: [[hal.locator('div[name=note_id]').first(), 'dalam']] });
});
