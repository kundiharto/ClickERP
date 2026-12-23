// Bab aplikasi/tindak-lanjut-piutang: faktur CV Kopi Sudut Kota lewat jatuh tempo; Maya mencari, membuka, dan menyiapkan pengingat.
// Pengingat TIDAK dikirim di sini. Mulai dari "awal".
import { alur, baru, isiBaris, pastikan, pilih, potret, simpanForm } from './pustaka.mjs';
import { bukaBaris, diModal, gulirKe, menuLagi, sebagai, tab, tekan, tenang } from './bantu-app.mjs';

await alur(async (hal) => {
  await sebagai(hal, 'maya', 'Keuangan & Akuntansi');
  await menuLagi(hal, 'Pelanggan', 'Faktur');
  await baru(hal);
  await pilih(hal, 'partner_id', 'Kopi Sudut', 'Kopi Sudut');
  await isiBaris(hal, 'Tambahkan baris', [['Pembersih Udara', 1]], 'quantity');
  await hal.locator('[name=invoice_date] input, [name=invoice_date] button').first().click();
  await hal.locator('[name=invoice_date] input').first().fill('02/11/2026');
  await hal.keyboard.press('Enter');
  await tenang(hal);
  await simpanForm(hal);
  await tekan(hal, 'Konfirmasi');
  await pastikan(hal, '.o_form_view', ['INV/2026/00002', '2 Nov']);

  await menuLagi(hal, 'Laporan', 'Umur Piutang');
  await pastikan(hal, '.o_action_manager', ['CV Kopi Sudut Kota', '2.775.000,00']);
  await potret(hal, 'tindak-lanjut-piutang/01-umur', { tanda: [[hal.getByText('31–60', { exact: true }).first(), 'atas'], [hal.getByText('CV Kopi Sudut Kota').first(), 'kanan']] });

  await menuLagi(hal, 'Pelanggan', 'Tindak Lanjut');
  await pastikan(hal, '.o_list_view', 'CV Kopi Sudut Kota');
  await potret(hal, 'tindak-lanjut-piutang/02-daftar', { tanda: [['.o_searchview'], [hal.locator('.o_data_row').first(), 'bawah']] });
  await bukaBaris(hal, 'Kopi Sudut');
  await tab(hal, 'Penagihan');
  await gulirKe(hal, hal.locator('.o_form_view').getByText('Tindak Lanjut Faktur').first());
  const tombolKirim = hal.locator('button[name=action_clickerp_followup_send]');
  await potret(hal, 'tindak-lanjut-piutang/03-penagihan', { tanda: [[hal.locator('div[name=followup_responsible_id]').first(), 'kiri'], [hal.locator('button[name=action_clickerp_overdue_invoices]'), 'kanan'], [tombolKirim, 'kanan']] });
  await tombolKirim.click();
  await diModal(hal, 'Kirim').waitFor();
  await tenang(hal);
  await pastikan(hal, '.modal', ['INV/2026/00002', '51 hari']);
  // Tabel bawaan tampil sebagai kode HTML mentah (cacat 21), jadi pesannya ditulis ulang.
  await hal.locator('.modal [name=body] [contenteditable=true]').first().click();
  await hal.keyboard.press('ControlOrMeta+a');
  for (const baris of ['Yth. CV Kopi Sudut Kota,', 'Faktur INV/2026/00002 sebesar Rp 2.775.000 jatuh tempo pada 2 November 2026 dan sudah lewat 51 hari. Mohon segera melakukan pembayaran. Jika sudah membayar, abaikan pesan ini.', 'Terima kasih, Maya Puspita']) {
    await hal.keyboard.type(baris);
    await hal.keyboard.press('Enter');
  }
  await hal.waitForTimeout(500);
  if ((await hal.locator('.modal').innerText()).includes('<table')) throw new Error('kode HTML masih ada di pesan');
  await pastikan(hal, '.modal', ['Rp 2.775.000 jatuh tempo', 'lewat 51 hari']);
  await potret(hal, 'tindak-lanjut-piutang/04-pesan', { tanda: [[hal.locator('.modal [name=subject]').first(), 'kanan'], [hal.locator('.modal [name=body]').first(), 'atas'], [diModal(hal, 'Kirim'), 'bawah']] });
});
