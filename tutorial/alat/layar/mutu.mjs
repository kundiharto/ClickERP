// Bab aplikasi/mutu: Ratna membuat titik kontrol penerimaan, Wulan memeriksa kiriman AC, Agus menindaklanjuti. Mulai dari "awal".
import { alur, baru, menuAtas, muatUlang, pastikan, pilih, potret, simpanForm, tombol } from './pustaka.mjs';
import { bukaBaris, diModal, isiKolom, sebagai, status, tab, tekan, tekanModal, tenang } from './bantu-app.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'ratna', 'Mutu');
  await menuAtas(hal, 'Konfigurasi', 'Titik Kontrol');
  await baru(hal);
  await hal.locator('[name=title] input, [name=title] textarea').first().fill('Timbang unit dalam ruangan');
  await pilih(hal, 'product_ids', 'AC Split', 'AC Split');
  await pilih(hal, 'picking_type_ids', 'Penerimaan', 'Penerimaan');
  await hal.locator('div[name=test_type] input').first().click();
  await hal.getByText('Pengukuran', { exact: true }).last().click();
  for (const [kolom, nilai] of [['unit', 'kg'], ['norm', '9'], ['tolerance_min', '8,5'], ['tolerance_max', '9,5']]) await isiKolom(hal, kolom, nilai);
  await potret(hal, 'mutu/01-titik-kontrol', { tanda: [[hal.locator('div[name=product_ids]').first(), 'bawah'], [hal.locator('div[name=picking_type_ids]').first(), 'bawah'], [hal.locator('div[name=test_type]').first(), 'kiri'], [hal.locator('div[name=tolerance_min]').first(), 'kiri']] });
  await simpanForm(hal);
  await pastikan(hal, '.o_form_view', 'QP00002');

  await sebagai(hal, 'wulan', 'Inventaris');
  await hal.locator('.o_kanban_record', { hasText: 'Penerimaan' }).first().getByRole('button').first().click();
  await tenang(hal);
  await bukaBaris(hal, 'Dingin Makmur');
  await tombol(hal, 'Validasi').click();
  await pastikan(hal, '.modal', 'Pemeriksaan mutu wajib yang belum dilakukan');
  await potret(hal, 'mutu/02-ditahan', { tanda: [[hal.getByRole('button', { name: /Mutu Tertunda/ }).first(), 'bawah']] });
  await tekanModal(hal, 'Tutup');
  await hal.getByRole('button', { name: /Mutu Tertunda/ }).first().click();
  await tenang(hal);
  await bukaBaris(hal, 'Timbang');
  await isiKolom(hal, 'measure', '8,1');
  await tombol(hal, 'Konfirmasi Hasil Ukur').click();
  await pastikan(hal, '.modal', 'di luar toleransi');
  await tekanModal(hal, 'Tutup');
  await tekan(hal, 'Gagal');
  await status(hal, 'Gagal');
  await potret(hal, 'mutu/03-gagal', { tanda: [[hal.locator('div[name=measure]').first(), 'kanan'], [hal.getByRole('button', { name: /Peringatan/ }).first(), 'kanan'], ['.o_statusbar_status']] });
  await hal.locator('.breadcrumb').getByText('WH/IN/00003').first().click({ timeout: 4000 }).catch(async () => {
    await hal.locator('.breadcrumb button').first().click();
    await hal.locator('.o-dropdown--menu').getByText('WH/IN/00003').click();
  });
  await tenang(hal);
  await tombol(hal, 'Validasi').click();
  await tenang(hal);
  await muatUlang(hal);
  await status(hal, 'Selesai');

  await sebagai(hal, 'agus', 'Mutu');
  await menuAtas(hal, 'Kontrol', 'Peringatan Mutu');
  await hal.locator('.o_kanban_record:not(.o_kanban_ghost)').first().click();
  await tenang(hal);
  await pilih(hal, 'reason_id', 'Bahan', 'Bahan baku');
  await tab(hal, 'Tindakan Korektif');
  await hal.locator('[name=action_corrective] .odoo-editor-editable').click();
  await hal.keyboard.type('Foto timbangan dikirim ke pemasok. Unit ditukar.');
  await simpanForm(hal);
  await hal.locator('.o_statusbar_status').getByText('Sedang Ditangani').click();
  await tenang(hal);
  await simpanForm(hal).catch(() => {});
  await status(hal, 'Sedang Ditangani');
  await potret(hal, 'mutu/04-peringatan', { tanda: [[hal.locator('div[name=reason_id]').first(), 'kiri'], [hal.locator('.nav-tabs').getByText('Tindakan Korektif'), 'atas'], ['.o_statusbar_status']] });
});
