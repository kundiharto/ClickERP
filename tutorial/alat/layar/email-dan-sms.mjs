// Bab "Email dan SMS marketing": daftar penerima, satu email dijadwalkan, satu SMS disiapkan. Tidak ada yang dikirim. Mulai dari "awal" (data 50).
import { alur, muatUlang, pastikan, pilih, simpanForm, tenang } from './pustaka.mjs';
import { foto, kancing, sebagai, sepi, tekan } from './bantu-jual.mjs';

await alur(async (hal) => {
  const f = hal.locator('.o_form_view'), jendela = hal.locator('.modal').first();
  const baru = async () => {
    await hal.locator('.o_list_button_add, .o-kanban-button-new').first().click();
    await hal.waitForSelector('.o_form_view');
    await sepi(hal);
    await tenang(hal);
  };
  await sebagai(hal, 'dimas', 'Email Marketing', 'Penerima', 'Milis');
  const milis = hal.locator('.o_kanban_record').filter({ hasText: 'Pelanggan Bandung Raya' });
  await pastikan(hal, '.o_kanban_view', ['Pelanggan Bandung Raya', 'Impor Kontak']);
  await foto(hal, 'email-dan-sms/01-milis', { potong: { x: 0, y: 0, width: 1280, height: 420 }, tanda: [[milis.getByText('Total', { exact: false }).first(), 'bawah'], [milis.getByText('Impor Kontak'), 'bawah']] });

  await sebagai(hal, 'dimas', 'Email Marketing');
  await baru();
  await f.locator('[name=subject] input').first().fill('Saatnya cek AC sebelum musim panas');
  await pilih(hal, 'contact_list_ids', 'Bandung Raya');
  // Galeri tata letak ada di dalam bingkai tersendiri.
  let pilihan;
  for (let i = 0; i < 40 && !pilihan; i++) {
    for (const b of hal.frames()) {
      const t = b.getByText('Teks Biasa', { exact: true }).filter({ visible: true });
      if (await t.count().catch(() => 0)) pilihan = t.first();
    }
    await hal.waitForTimeout(500);
  }
  await pilihan.click();
  let isi;
  for (let i = 0; i < 40 && !isi; i++) {
    for (const b of hal.frames().slice(1)) if (await b.locator('[contenteditable=true]').count().catch(() => 0)) isi = b.locator('[contenteditable=true]').first();
    await hal.waitForTimeout(500);
  }
  await hal.waitForTimeout(1500);
  const bingkai = hal.locator('.o_form_view iframe:visible').first();
  const k = await bingkai.boundingBox();
  await hal.mouse.click(k.x + 90, k.y + 28); // baris kosong pertama
  await hal.keyboard.type('Halo, musim panas segera tiba. Tim kami siap membersihkan dan memeriksa AC Anda.', { delay: 15 });
  await hal.keyboard.press('Enter');
  await hal.keyboard.type('Hubungi 021 5550 0100 untuk memilih jadwal.', { delay: 15 });
  await hal.waitForTimeout(500);
  await simpanForm(hal);
  await sepi(hal);
  await foto(hal, 'email-dan-sms/02-email', { tanda: [[f.locator('[name=contact_list_ids]').first(), 'kanan'], [kancing(hal, 'Tes'), 'kanan'], [kancing(hal, 'Jadwal'), 'bawah']] });
  await tekan(hal, 'Jadwal');
  await jendela.locator('input').first().fill('15/01/2027 09:00:00');
  await hal.keyboard.press('Tab');
  await tenang(hal);
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k1.png` });
  await kancing(hal, 'Jadwal', '.modal').click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await sepi(hal);
  await muatUlang(hal);
  console.log((await f.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 700));
  await pastikan(hal, '.o_form_view', ['Dalam Antrian', '15 Jan']);
  await foto(hal, 'email-dan-sms/03-jadwal', { tanda: [[f.locator('.alert:visible').first(), 'bawah'], [kancing(hal, 'Batal'), 'bawah']] });
  await tekan(hal, 'Batal'); // supaya tidak ada yang tertinggal di antrean
  await pastikan(hal, '.o_form_view', 'Draft');

  await sebagai(hal, 'dimas', 'SMS Marketing');
  await baru();
  await f.locator('[name=sms_subject] input').first().fill('Pengingat cek AC');
  await pilih(hal, 'contact_list_ids', 'Bandung Raya');
  await f.locator('[name=body_plaintext] textarea').fill('PT Sejuk Karya: waktunya cek AC Anda. Hubungi 021 5550 0100 untuk jadwal.');
  await tenang(hal);
  console.log((await f.locator('[name=body_plaintext]').first().evaluate((e) => e.parentElement.innerText)).slice(0, 300));
  await simpanForm(hal);
  await foto(hal, 'email-dan-sms/04-sms', { tanda: [[f.locator('[name=body_plaintext]').first(), 'bawah']] });
});
