// Bab aplikasi/perubahan-teknik: Agus mengajukan ECO, Ratna merevisi BoM, menyetujui, dan menerapkannya. Mulai dari "awal".
// Tombol "Tahap Berikutnya" tidak tampil (cacat yang sudah dilaporkan), jadi kartunya digeser di tampilan kanban.
import { alur, menuAtas, pastikan, potret, simpanForm, tombol } from './pustaka.mjs';
import { bukaBaris, gulirKe, isiSel, sebagai, tab, tekan, tenang } from './bantu-app.mjs';

const kartu = (hal) => hal.locator('.o_kanban_record:not(.o_kanban_ghost)').first();

await alur(async (hal) => {
  await sebagai(hal, 'agus', 'Manufaktur');
  await menuAtas(hal, 'Produk', 'Daftar Kebutuhan Material (BOM)');
  await bukaBaris(hal, 'SK-200');
  await hal.getByRole('button', { name: /Ajukan ECO/ }).first().click();
  await tenang(hal);
  await hal.locator('[name=title] input, [name=title] textarea').first().fill('Filter ganda untuk SK-200');
  await tab(hal, 'Deskripsi');
  await hal.locator('[name=note] .odoo-editor-editable').click();
  await hal.keyboard.type('Klinik meminta udara lebih bersih. Pasang dua filter HEPA per unit.');
  await simpanForm(hal);
  await pastikan(hal, '.o_form_view', 'ECO00001');
  await potret(hal, 'perubahan-teknik/01-ajukan', { tanda: [[hal.locator('[name=title]').first(), 'kanan'], [hal.locator('.nav-tabs').getByText('Deskripsi'), 'kanan']] });

  await sebagai(hal, 'ratna', 'Manufaktur');
  await menuAtas(hal, 'Produk', 'Perubahan Teknik (ECO)');
  await kartu(hal).click();
  await tenang(hal);
  await tombol(hal, 'Buat / Buka Revisi BoM').click();
  await pastikan(hal, '.o_form_view', ['Diarsipkan'].map((t) => t.toUpperCase()));
  await tenang(hal);
  await isiSel(hal, 2, 'product_qty', 2);
  await simpanForm(hal);
  await potret(hal, 'perubahan-teknik/02-revisi', { tanda: [[hal.locator('div[name=version]').first(), 'kiri'], [hal.locator('.o_data_row').nth(2).locator('td[name=product_qty]'), 'kiri']] });

  await menuAtas(hal, 'Produk', 'Perubahan Teknik (ECO)');
  const a = await kartu(hal).boundingBox();
  const b = await hal.locator('.o_kanban_group', { hasText: 'Persetujuan' }).first().boundingBox();
  await potret(hal, 'perubahan-teknik/03-tahap', { tanda: [[kartu(hal), 'bawah'], [hal.locator('.o_kanban_group').nth(2).locator('.o_kanban_header'), 'bawah']] });
  await hal.mouse.move(a.x + a.width / 2, a.y + 15);
  await hal.mouse.down();
  await hal.waitForTimeout(400);
  await hal.mouse.move(a.x + a.width / 2 + 20, a.y + 25, { steps: 5 });
  await hal.mouse.move(b.x + b.width / 2, b.y + 100, { steps: 20 });
  await hal.waitForTimeout(400);
  await hal.mouse.up();
  await tenang(hal);
  await kartu(hal).click();
  await tenang(hal);
  await tekan(hal, 'Bandingkan Perubahan');
  await tab(hal, 'Perubahan');
  await pastikan(hal, '.o_form_view', ['Diubah', 'Filter HEPA', '1.0', '2.0']);
  await tab(hal, 'Persetujuan');
  await hal.locator('.o_data_row').getByRole('button', { name: 'Setujui' }).first().click();
  await tombol(hal, 'Terapkan Perubahan').waitFor();
  await tenang(hal);
  await tab(hal, 'Perubahan');
  await gulirKe(hal, hal.locator('.nav-tabs').first());
  await potret(hal, 'perubahan-teknik/04-terapkan', { tanda: [[hal.locator('.nav-tabs').getByText('Perubahan', { exact: true }), 'atas'], [hal.locator('.o_data_row').first(), 'bawah']] });
  await tekan(hal, 'Terapkan Perubahan');
  await pastikan(hal, '.o_form_view', 'Tanggal Diterapkan 23 Des');
  await menuAtas(hal, 'Produk', 'Daftar Kebutuhan Material (BOM)');
  await bukaBaris(hal, 'SK-200');
  await pastikan(hal, '.o_form_view', ['[FLT-HEPA] Filter HEPA SK-200 2,00', 'BoM Sebelumnya']);
});
