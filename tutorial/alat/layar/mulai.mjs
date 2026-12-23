// Gambar bab "Mulai dari sini". Mulai dari titik simpan "tim", supaya dashboard berisi angka.
import { ALAMAT, alur, ciutkanSidebar, keluar, masuk, menuAtas, menuKiri, potret, tenang } from './pustaka.mjs';

const termuat = async (hal) => {
  await hal.locator('.ck-kpi-value').first().waitFor({ timeout: 90000 });
  await hal.waitForFunction(() => !document.querySelector('.ck-skeleton'), null, { timeout: 60000 });
  await hal.waitForTimeout(1500); // angka lama tampil pudar sampai yang baru datang
};

await alur(async (hal) => {
  await hal.goto(`${ALAMAT}/web/login`, { timeout: 60000 });
  await hal.locator('input[name=login]').waitFor();
  await tenang(hal);
  const kotak = await hal.locator('.oe_login_form').boundingBox();
  await potret(hal, 'mulai/01-masuk', {
    tanda: [['input[name=login]'], ['input[name=password]'], ['.oe_login_form button[type=submit]']],
    potong: { x: kotak.x - 150, y: kotak.y - 20, width: kotak.width + 300, height: 238 },
  });

  await masuk(hal, 'ratna');
  await termuat(hal);
  const cari = hal.getByPlaceholder('Cari dokumen, kontak');
  await potret(hal, 'mulai/02-layar', { tanda: [['.ck-nav', 'dalam'], [cari, 'bawah'], ['.o_user_menu', 'bawah']] });
  await potret(hal, 'mulai/03-dashboard', { tanda: [['.ck-views', 'bawah'], ['.ck-kpis', 'dalam'], ['.ck-period', 'bawah']] });
  await hal.getByText('Perlu Perhatian', { exact: true }).first().evaluate((el) => el.scrollIntoView({ block: 'start' }));
  await tenang(hal);
  await potret(hal, 'mulai/04-perhatian');
  await hal.locator('.ck-views').evaluate((el) => el.scrollIntoView({ block: 'end' }));
  await hal.locator('.ck-views').getByText('Keuangan').click();
  await tenang(hal);
  // Berpindah sudut pandang kadang memunculkan "Oops!" (cacat 31 di catatan serah terima); angkanya tetap benar setelah ditutup.
  const oops = hal.locator('.modal').getByRole('button', { name: 'Tutup' }).last();
  if (await oops.isVisible()) await oops.click();
  await termuat(hal);
  await potret(hal, 'mulai/05-keuangan');
  await cari.fill('klinik');
  await hal.getByText('PT Klinik Sehat Bersama', { exact: true }).first().waitFor();
  await hal.getByText('Mencari').waitFor({ state: 'hidden' });
  await potret(hal, 'mulai/06-cari');
  await hal.keyboard.press('Escape');

  // Pengaturan hanya terlihat oleh administrator teknis
  await keluar(hal);
  await masuk(hal, 'admin');
  await ciutkanSidebar(hal);
  await hal.goto(`${ALAMAT}/odoo/settings`, { timeout: 60000 });
  await hal.locator('.app_settings_block').first().waitFor({ timeout: 240000 });
  await tenang(hal);
  await potret(hal, 'mulai/07-pengaturan', { tanda: [['.settings_tab', 'dalam'], [hal.getByText('Update Info'), 'kanan'], [hal.getByText('Kelola User'), 'kanan']] });
  await menuAtas(hal, 'User & Perusahaan', 'User');
  const dimas = hal.locator('.o_data_row', { hasText: 'Dimas' });
  await dimas.waitFor();
  await potret(hal, 'mulai/08-pengguna', { tanda: [[hal.getByRole('button', { name: 'Baru', exact: true }), 'bawah']] });
  await dimas.locator('td.o_data_cell').nth(1).click();
  const peran = hal.getByText('Peran ClickERP', { exact: true }).last();
  await peran.waitFor();
  await tenang(hal);
  await peran.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await potret(hal, 'mulai/09-peran');
  await menuAtas(hal, 'User & Perusahaan', 'Perusahaan');
  await hal.locator('.o_data_row td[name=name]').first().click({ timeout: 90000 });
  await hal.locator('.o_form_view').waitFor();
  await tenang(hal);
  console.log('PERUSAHAAN', (await hal.locator('.o_form_view').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  await potret(hal, 'mulai/10-perusahaan');
});
