// Bab "Prospek dan CRM": Dimas mencatat peluang CV Kopi Sudut Kota sampai penawaran, lalu menutup peluang klinik. Mulai dari "awal".
import { alur, baru, isiBaris, menuKiri, muatUlang, pastikan, simpanForm, tenang } from './pustaka.mjs';
import { diModal, foto, gulirAtas, kancing, sebagai, tekan, tekanModal } from './bantu-jual.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'dimas', 'CRM');
  await baru(hal);
  const cepat = hal.locator('.o_kanban_quick_create');
  await cepat.locator('[name=partner_id] input').first().fill('Kopi');
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'CV Kopi Sudut Kota' }).first().click();
  await tenang(hal);
  await cepat.locator('[name=name] input').fill('Pembersih udara untuk dua cabang');
  await cepat.locator('[name=expected_revenue] input').fill('5000000');
  await foto(hal, 'crm/01-peluang-baru', { tanda: [[cepat.locator('[name=partner_id]').first(), 'kanan'], [cepat.locator('[name=name]').first(), 'kanan'], [kancing(hal, 'Tambah', '.o_kanban_quick_create'), 'bawah']] });
  await tekan(hal, 'Tambah', '.o_kanban_quick_create');
  const kartu = (teks) => hal.locator('.o_kanban_record:not(.o_kanban_ghost)').filter({ hasText: teks }).first();
  if (await cepat.isVisible()) { await hal.keyboard.press('Escape'); await tenang(hal); }
  await kartu('dua cabang').locator('.fw-bold, span').first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);

  await tekan(hal, 'Aktivitas');
  const jendela = hal.locator('.modal');
  await jendela.getByText('Panggilan', { exact: true }).click();
  await tenang(hal);
  await jendela.locator('[name=summary] input').fill('Tanyakan luas ruangan kedua cabang');
  await foto(hal, 'crm/02-aktivitas', { tanda: [[jendela.getByText('Panggilan', { exact: true }), 'atas'], [jendela.locator('[name=date_deadline]').first(), 'kanan'], [diModal(hal, 'Simpan'), 'bawah']] });
  await tekanModal(hal, 'Simpan');
  await gulirAtas(hal);
  const tahap = async (nama) => { await hal.locator('.o_statusbar_status button', { hasText: nama }).first().click(); await tenang(hal); };
  await tahap('Berkualifikasi');

  await tekan(hal, 'Penawaran Baru');
  await isiBaris(hal, 'Tambahkan Baris', [['Pembersih', 2]], 'product_uom_qty');
  await simpanForm(hal);
  await pastikan(hal, '.o_form_view', ['5.000.000,00', '5.550.000,00']);
  await hal.locator('.breadcrumb-item a, .breadcrumb a', { hasText: 'dua cabang' }).first().click();
  await tenang(hal);
  await tahap('Proposisi');
  await muatUlang(hal);
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Proposisi');
  await foto(hal, 'crm/03-peluang', { tanda: [[hal.getByRole('button', { name: /1\s*Penawaran|Penawaran\s*1/ }).first(), 'kanan'], ['.o_statusbar_status', 'bawah'], [kancing(hal, 'Berhasil'), 'bawah'], [kancing(hal, 'Gagal'), 'bawah']] });

  // Peluang klinik sudah menjadi pesanan
  await menuKiri(hal, 'CRM');
  await kartu('Klinik').locator('.fw-bold, span').first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await tekan(hal, 'Berhasil');
  await hal.waitForTimeout(1500);
  await menuKiri(hal, 'CRM');
  await kartu('dua cabang').waitFor();
  await hal.locator('.o_kanban_group', { hasText: 'Berhasil' }).first().evaluate((el) => el.scrollIntoView({ inline: 'end' }));
  await tenang(hal);
  await foto(hal, 'crm/04-pipeline', { tanda: [[kartu('dua cabang'), 'bawah'], [kartu('Klinik'), 'bawah']] });
});
