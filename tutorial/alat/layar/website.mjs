// Bab "Website dan pelacak tautan": mengisi beranda, lalu membuat tautan pendek yang menghitung klik. Mulai dari "awal" (data 52).
import { alur, muatUlang, simpanForm, tenang, ALAMAT } from './pustaka.mjs';
import { foto, sebagai, sepi } from './bantu-jual.mjs';

await alur(async (hal) => {
  // Halaman website tampil di dalam bingkai.
  const situs = async (isi) => {
    for (let i = 0; i < 80; i++) {
      for (const b of hal.frames().slice(1)) if (await b.locator(isi).first().isVisible().catch(() => false)) return b.locator(isi).first();
      await hal.waitForTimeout(500);
    }
    throw new Error(`Bingkai website tidak memuat ${isi}`);
  };
  await hal.setViewportSize({ width: 1500, height: 800 });
  await sebagai(hal, 'ratna', 'Website');
  const edit = hal.locator('.o_menu_systray').getByText('Edit', { exact: true }).first();
  await edit.waitFor({ timeout: 90000 });
  await situs('#wrap');
  await hal.mouse.move(700, 600);
  await hal.waitForTimeout(3000);
  await foto(hal, 'website/01-beranda', { potong: { x: 0, y: 0, width: 1500, height: 480 }, tanda: [[edit, 'bawah'], [hal.locator('.o_menu_systray').getByText('Terpublikasi').first(), 'bawah']] });

  await edit.click();
  await hal.getByText('Blocks').first().waitFor({ timeout: 90000 });
  await hal.waitForTimeout(3000);
  await hal.locator('.o_snippet').filter({ hasText: /^\s*Teks\s*$/ }).first().click();
  const pratinjau = hal.frameLocator('.modal iframe').locator('.o_snippet_preview_wrap[data-snippet-id=s_title]').first();
  await pratinjau.waitFor({ timeout: 60000 });
  await hal.waitForTimeout(2000);
  await pratinjau.click();
  const judul = await situs('#wrap .s_title h1, #wrap .s_title h2');
  await hal.waitForTimeout(1500);
  await judul.click({ clickCount: 3 });
  await hal.keyboard.type('Ruangan sejuk, pekerjaan lancar', { delay: 25 });
  const telepon = await situs('header :text("555-555-5556")');
  await telepon.click({ clickCount: 3 });
  await hal.waitForTimeout(500);
  await hal.keyboard.type('+62 22 5550 0112', { delay: 25 });
  await judul.click();
  await hal.waitForTimeout(1000);
  const simpan = hal.getByRole('button', { name: 'Simpan' }).first();
  console.log('judul', await judul.innerText());
  await hal.getByText('Blocks').first().click(); // memilih teks memindahkan panel ke tab lain
  await hal.waitForTimeout(800);
  await foto(hal, 'website/02-ubah', { tanda: [[hal.locator('.o_snippet').filter({ hasText: /^\s*Teks\s*$/ }).first(), 'dalam'], [simpan, 'bawah']] });
  await simpan.click();
  await edit.waitFor({ timeout: 90000 });
  await situs('#wrap :text("Ruangan sejuk")');
  await hal.getByText('Memuat...').filter({ visible: true }).first().waitFor({ state: 'hidden', timeout: 120000 });
  await hal.waitForTimeout(1500);
  await foto(hal, 'website/03-hasil', { potong: { x: 0, y: 0, width: 1500, height: 480 } });
  await hal.setViewportSize({ width: 1280, height: 800 });

  // Tautan pendek
  const f = hal.locator('.o_form_view');
  await sebagai(hal, 'dimas', 'Email Marketing', 'Konfigurasi', 'Pelacak Link');
  await hal.locator('.o_list_button_add').first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await f.locator('[name=url] input').fill(`${ALAMAT}/contactus`);
  await f.locator('[name=title] input').fill('Halaman Hubungi Kami');
  await simpanForm(hal);
  await sepi(hal);
  const kode = await f.locator('[name=code] input').inputValue();
  // Dua orang membuka tautannya
  for (let i = 0; i < 2; i++) {
    const tamu = await hal.context().browser().newContext({ extraHTTPHeaders: { 'X-Forwarded-For': `198.51.100.${i + 10}` } });
    const p = await tamu.newPage();
    await p.goto(`${ALAMAT}/r/${kode}`);
    if (!p.url().includes('/contactus')) throw new Error(p.url());
    await tamu.close();
  }
  await muatUlang(hal);
  await sepi(hal);
  console.log((await hal.locator('.oe_stat_button').allInnerTexts()).join(' | '));
  await foto(hal, 'website/04-tautan', { potong: { x: 0, y: 0, width: 1280, height: 560 }, tanda: [[f.locator('[name=url]').first(), 'kanan'], [f.locator('[name=code]').first(), 'kanan'], [hal.locator('.oe_stat_button').filter({ hasText: 'Klik' }), 'kanan']] });
});
