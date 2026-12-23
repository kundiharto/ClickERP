// Bab "Administrasi sistem": impor kontak dari berkas, ekspor daftar, dan menonaktifkan akun. Mulai dari "awal".
import { writeFile } from 'node:fs/promises';
import { ALAMAT, alur, pastikan, tenang } from './pustaka.mjs';
import { foto, menuLagi, sebagai, sepi } from './bantu-jual.mjs';

await alur(async (hal) => {
  const teks = async (tanda, p = '.o_action_manager', n = 1200) => console.log(tanda, (await hal.locator(p).last().innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, n));
  const gerigi = async (nama) => {
    await hal.locator('.o_cp_action_menus .o-dropdown, .o_control_panel .o_cp_action_menus button').first().click();
    await tenang(hal);
    console.log('MENU', (await hal.locator('.o-dropdown--menu').last().innerText()).replace(/\n+/g, ' | '));
    await hal.locator('.o-dropdown--menu').getByText(nama).first().click();
    await sepi(hal); await tenang(hal);
  };
  const daftar = `${process.env.KERJA ?? '/tmp'}/pelanggan-baru.csv`;
  await writeFile(daftar, 'Nama,Telepon,Email,Kota\nPT Hotel Melati Contoh,+62 22 55500411,kantor@hotelmelati.example.com,Bandung\nCV Toko Roti Contoh,+62 22 55500412,toko@rotimanis.example.com,Bandung\nKlinik Gigi Contoh,+62 22 55500413,halo@klinikgigi.example.com,Cimahi\n');
  await sebagai(hal, 'admin', 'Kontak');
  await hal.locator('.o_cp_switch_buttons .o_list, button.o_list').first().click().catch(() => {});
  await tenang(hal);
  await gerigi(/Impor/);
  await hal.locator('input[type=file]').first().setInputFiles(daftar);
  await sepi(hal); await tenang(hal); await hal.waitForTimeout(1500);
  await teks('IMPOR', '.o_action_manager', 1800);
  await foto(hal, 'administrasi/01-impor', { tanda: [[hal.getByRole('button', { name: /^(Uji|Tes|Test)/ }).first(), 'bawah'], [hal.getByRole('button', { name: /^Impor$/ }).first(), 'bawah']] });
  await hal.getByRole('button', { name: /^(Uji|Tes|Test)/ }).first().click();
  await sepi(hal); await tenang(hal);
  await teks('UJI', '.o_action_manager', 700);
  await foto(hal, 'administrasi/02-uji');
  await hal.getByRole('button', { name: /^Impor$/ }).first().click();
  await sepi(hal); await tenang(hal); await hal.waitForTimeout(1500);
  await pastikan(hal, '.o_action_manager', ['Hotel Melati']);

  await hal.locator('.o_data_row', { hasText: 'Contoh' }).first().locator('input[type=checkbox]').click();
  await tenang(hal);
  await gerigi(/Ekspor/);
  await teks('EKSPOR', '.modal', 1200);
  await foto(hal, 'administrasi/03-ekspor');
  await hal.keyboard.press('Escape'); await tenang(hal);

  await hal.goto(`${ALAMAT}/odoo/settings`, { timeout: 60000 });
  await hal.locator('.app_settings_block').first().waitFor({ timeout: 240000 });
  await sepi(hal); await tenang(hal);
  await teks('PENGATURAN', '.o_action_manager', 500);
  await menuLagi(hal, 'ClickERP');
  console.log('CLICKERP', (await hal.locator('.o-dropdown--menu').last().innerText()).replace(/\n+/g, ' | '));
  await foto(hal, 'administrasi/04-menu');
});
