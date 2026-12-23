// Bab aplikasi/maintenance: Ratna mendaftarkan bor, Agus melaporkan kerusakan lalu menjadwalkan perawatan rutin. Mulai dari "awal".
import { alur, baru, menuAtas, pastikan, pilih, potret, simpanForm } from './pustaka.mjs';
import { isiKolom, sebagai, status, tab, tenang } from './bantu-app.mjs';

const tahap = (hal, nama) => hal.locator('.o_statusbar_status').getByText(nama, { exact: true }).click();
// Tahap di atas hanya menunjukkan kemajuan. Status di kanan judul yang menutup permintaan dan membuat ulangannya.
const keadaan = async (hal, nama) => {
  await hal.locator('div[name=state] button').first().click();
  await hal.locator('.o-dropdown--menu').getByText(nama, { exact: true }).click();
  await tenang(hal);
};

await alur(async (hal) => {
  await sebagai(hal, 'ratna', 'Maintenance');
  await hal.locator('.o_menu_sections').getByText('Peralatan').click();
  await tenang(hal);
  await baru(hal);
  await isiKolom(hal, 'name', 'Bor Duduk');
  await pilih(hal, 'employee_id', 'Agus', 'Agus');
  await pilih(hal, 'technician_user_id', 'Agus', 'Agus');
  await tab(hal, 'Informasi Produk');
  await isiKolom(hal, 'serial_no', 'BD-2024-07');
  await simpanForm(hal);
  await potret(hal, 'maintenance/01-peralatan', { tanda: [[hal.locator('div[name=employee_id]').first(), 'kiri'], [hal.locator('div[name=technician_user_id]').first(), 'kiri'], [hal.locator('div[name=serial_no]').first(), 'bawah']] });

  await sebagai(hal, 'agus', 'Maintenance');
  await menuAtas(hal, 'Maintenance', 'Permintaan Maintenance');
  await baru(hal);
  await isiKolom(hal, 'name', 'Bor berbunyi kasar');
  await pilih(hal, 'equipment_id', 'Bor', 'Bor Duduk');
  await hal.locator('[name=description] .odoo-editor-editable').click();
  await hal.keyboard.type('Berbunyi sejak pagi saat putaran tinggi. Mata bor sudah diganti, masih sama.');
  await simpanForm(hal);
  await potret(hal, 'maintenance/02-perbaikan', { tanda: [[hal.locator('div[name=equipment_id]').first(), 'kiri'], [hal.locator('div[name=maintenance_type]').first(), 'kanan'], [hal.locator('div[name=schedule_date]').first(), 'bawah'], ['.o_statusbar_status']] });
  await tahap(hal, 'Dalam Proses');
  await tenang(hal);
  await tahap(hal, 'Diperbaiki');
  await tenang(hal);
  await status(hal, 'Diperbaiki');
  await keadaan(hal, 'Selesai');

  await menuAtas(hal, 'Maintenance', 'Permintaan Maintenance');
  await baru(hal);
  await isiKolom(hal, 'name', 'Bersihkan dan lumasi bor');
  await pilih(hal, 'equipment_id', 'Bor', 'Bor Duduk');
  await hal.locator('div[name=maintenance_type]').getByText('Pencegahan').click();
  await tenang(hal);
  await hal.locator('div[name=recurring_maintenance] input').check();
  await tenang(hal);
  await isiKolom(hal, 'repeat_interval', 1);
  await simpanForm(hal);
  await potret(hal, 'maintenance/03-rutin', { tanda: [[hal.locator('div[name=maintenance_type]').first(), 'kanan'], [hal.locator('div[name=recurring_maintenance]').first(), 'kanan'], [hal.locator('div[name=repeat_interval]').locator('..'), 'bawah']] });
  await tahap(hal, 'Diperbaiki');
  await tenang(hal);
  await keadaan(hal, 'Selesai');
  await menuAtas(hal, 'Maintenance', 'Permintaan Maintenance');
  await pastikan(hal, '.o_action_manager', 'Bersihkan dan lumasi bor');
  await hal.locator('.o_menu_sections').getByText('Peralatan').click();
  await tenang(hal);
  await hal.locator('.o_kanban_record', { hasText: 'Bor Duduk' }).first().click();
  await tenang(hal);
  await tab(hal, 'Maintenance');
  await potret(hal, 'maintenance/04-riwayat', { tanda: [[hal.locator('button[name=action_open_matching_job_positions], .o-form-buttonbox button', { hasText: 'Maintenance' }).first(), 'kanan']] });
});
