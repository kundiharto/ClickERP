// Bab "Penawaran dan pesanan", bagian Ajukan Diskon: pelanggan menawar, Dimas mengajukan, Ratna memutuskan. Mulai dari "awal".
import { alur, isiBaris, muatUlang, pastikan, pilih, baru, simpanForm, tenang } from './pustaka.mjs';
import { bukaBaris, foto, kancing, sebagai, sepi, tekan } from './bantu-jual.mjs';

const isi = async (hal, apa, wadah = '.o_action_manager') => console.log(apa, (await hal.locator(wadah).first().innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1500));

await alur(async (hal) => {
  const jendela = hal.locator('.modal').first();
  await sebagai(hal, 'dimas', 'Penjualan');
  await baru(hal);
  await pilih(hal, 'partner_id', 'Kopi', 'CV Kopi Sudut Kota');
  await isiBaris(hal, 'Tambahkan Baris', [['AC Split', 2]], 'product_uom_qty');
  await simpanForm(hal);
  await tekan(hal, 'Kirim');
  await jendela.waitFor({ timeout: 120000 }); // surat PDF pertama lama dibuat saat server baru menyala
  await tenang(hal);
  await jendela.locator('footer button.btn-primary').first().click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await sepi(hal);
  await muatUlang(hal);
  const nomor = (await hal.locator('.o_form_view .oe_title, .o_form_view h1').first().innerText()).match(/S\d+/)[0];

  // 1. Mengajukan
  await tekan(hal, 'Ajukan Diskon');
  await jendela.waitFor();
  const baris = jendela.locator('.o_data_row').first();
  await baris.locator('[name=discount]').first().click();
  await jendela.locator('.o_selected_row [name=discount] input').fill('5');
  await hal.keyboard.press('Tab');
  await sepi(hal);
  await jendela.getByText('Isi Disc.%').click();
  await tenang(hal);
  await isi(hal, 'JENDELA', '.modal');
  const alasan = jendela.locator('[name=reason_code]').first();
  console.log('ALASAN', await alasan.evaluate((el) => [...el.querySelectorAll('option')].map((o) => o.textContent)));
  if (await alasan.locator('select').count()) await alasan.locator('select').selectOption({ index: 1 });
  else { await alasan.locator('input').click(); await hal.locator('.o_select_menu_item').first().click(); }
  await tenang(hal);
  await foto(hal, 'ajukan-diskon/01-ajukan', { tanda: [[baris.locator('[name=discount]').first(), 'atas'], [baris.locator('[name=status]').first(), 'atas'], [alasan, 'kanan'], [kancing(hal, 'Ajukan', '.modal'), 'kanan']] });
  await kancing(hal, 'Ajukan', '.modal').click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await sepi(hal);
  await muatUlang(hal);
  await isi(hal, 'MENUNGGU');
  await foto(hal, 'ajukan-diskon/02-menunggu', { tanda: [[hal.locator('.o_form_view .alert', { hasText: 'menunggu keputusan' }).first(), 'dalam']] });

  // 2. Memutuskan
  await sebagai(hal, 'ratna', 'Penjualan', 'Order', 'Pengajuan Diskon');
  await isi(hal, 'DAFTAR');
  await bukaBaris(hal, nomor);
  await isi(hal, 'PENGAJUAN');
  await foto(hal, 'ajukan-diskon/03-putuskan', { tanda: [[kancing(hal, 'Setujui'), 'bawah'], [kancing(hal, 'Tolak'), 'bawah'], [hal.locator('.o_form_view [name=amount_new]').first(), 'kanan']] });
  const angka = hal.locator('.o_form_view .o_data_row').first();
  await foto(hal, 'ajukan-diskon/03-ubah-angka', { tanda: [[angka.locator('[name=ok_price]').first(), 'atas'], [angka.locator('[name=ok_min_qty]').first(), 'bawah']] });
  await tekan(hal, 'Setujui');
  await sepi(hal);

  // 3. Hasilnya bagi Dimas
  await sebagai(hal, 'dimas', 'Penjualan');
  await bukaBaris(hal, nomor);
  await isi(hal, 'HASIL');
  await pastikan(hal, '.o_form_view', ['3.800.000']).catch(() => pastikan(hal, '.o_form_view', ['5,00']));
  await foto(hal, 'ajukan-diskon/04-revisi', { tanda: [[hal.locator('.o_form_view [name=quote_revision]').first(), 'kanan'], [kancing(hal, 'Kirim'), 'bawah']] });
});
