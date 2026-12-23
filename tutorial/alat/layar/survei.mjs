// Bab "Survei": dua pertanyaan dibuat, dibagikan lewat tautan, diisi tiga pelanggan, lalu hasilnya dibaca. Mulai dari "awal".
import { alur, ALAMAT, muatUlang, pastikan, tenang } from './pustaka.mjs';
import { foto, kancing, sebagai, sepi, tekan } from './bantu-jual.mjs';

await alur(async (hal) => {
  const f = hal.locator('.o_form_view'), jendela = hal.locator('.modal').first();
  const pertanyaan = async (teks) => {
    await f.getByText('Tambahkan pertanyaan', { exact: true }).click();
    await jendela.waitFor();
    await tenang(hal);
    await jendela.locator('[name=title] input, [name=title] textarea').first().fill(teks);
  };
  const tutup = async () => {
    await kancing(hal, 'Simpan & Tutup', '.modal').click();
    await jendela.waitFor({ state: 'detached' });
    await sepi(hal);
    await tenang(hal);
  };
  await sebagai(hal, 'ratna', 'Survei');
  await hal.locator('.o_list_button_add, .o-kanban-button-new').first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await f.locator('[name=title] input, [name=title] textarea').first().fill('Kepuasan pemasangan AC');
  await pertanyaan('Seberapa puas Anda dengan pemasangan kami?');
  for (const jawaban of ['Sangat puas', 'Cukup puas', 'Kurang puas']) {
    await jendela.getByText('Tambahkan baris').click();
    await hal.waitForTimeout(400);
    await jendela.locator('.o_selected_row [name=value] input, .o_selected_row [name=value] textarea').first().fill(jawaban);
  }
  await jendela.locator('.modal-title').click();
  await tenang(hal);
  await foto(hal, 'survei/01-pertanyaan', { tanda: [[jendela.getByText('Pilihan Tunggal').first(), 'atas'], [jendela.locator('[name=title]').first(), 'kanan'], [jendela.locator('.o_data_row').first(), 'dalam'], [kancing(hal, 'Simpan & Tutup', '.modal'), 'atas']] });
  await tutup();
  await pertanyaan('Apa yang bisa kami perbaiki?');
  await jendela.getByText('Teks Panjang').click();
  await tutup();
  await pastikan(hal, '.o_form_view', ['Pilihan Tunggal', 'Teks Panjang']);
  await tekan(hal, 'Bagikan');
  await jendela.waitFor();
  await sepi(hal);
  const tautan = (await jendela.locator('[name=survey_start_url]').innerText()).trim();
  await foto(hal, 'survei/02-bagikan', { tanda: [[jendela.locator('[name=survey_start_url]').first(), 'bawah'], [jendela.locator('[name=send_email]').first(), 'kanan']] });
  await kancing(hal, 'Tutup', '.modal').click();
  await jendela.waitFor({ state: 'detached' });

  // Tiga pelanggan mengisinya tanpa masuk ke ClickERP
  for (const [i, [pilihan, saran]] of [['Sangat puas', 'Teknisi datang tepat waktu.'], ['Sangat puas', 'Mohon beri kabar sebelum datang.'], ['Cukup puas', 'Selang pembuangan kurang rapi.']].entries()) {
    const tamu = await hal.context().browser().newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1.5, locale: 'id-ID', timezoneId: 'Asia/Jakarta' });
    if (process.env.TEMA === 'gelap') await tamu.addCookies([{ name: 'color_scheme', value: 'dark', url: ALAMAT }]);
    const p = await tamu.newPage();
    await p.goto(tautan.replace(/^https?:\/\/[^/]+/, ALAMAT), { timeout: 60000 });
    await p.getByRole('button', { name: 'Mulai Survei' }).click();
    await p.getByText(pilihan, { exact: true }).click();
    await p.waitForTimeout(800);
    if (!i) await foto(p, 'survei/03-mengisi', { potong: { x: 200, y: 0, width: 880, height: 440 } });
    await p.getByRole('button', { name: 'Lanjutkan' }).click();
    await p.locator('textarea').first().fill(saran);
    await p.getByRole('button', { name: 'Kirim' }).first().click();
    await p.getByText('Tinjau jawaban').waitFor();
    await tamu.close();
  }
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', ['Partisipan', 'Lihat hasil']);
  await hal.goto(`${ALAMAT}/survey/results/${hal.url().match(/(\d+)(?!.*\d)/)[1]}`, { timeout: 60000 }); // sama dengan tombol Lihat hasil
  await hal.waitForTimeout(3000);
  console.log(hal.url(), (await hal.locator('body').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k1.png`, fullPage: true });
  await foto(hal, 'survei/04-hasil');
});
