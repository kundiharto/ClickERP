// Bab "Persetujuan": Ratna menetapkan penyetuju, Fajar meminta pembelian alat, Ratna menyetujui. Mulai dari "awal".
import { alur, pastikan, simpanForm, tenang } from './pustaka.mjs';
import { bukaBaris, foto, isiKolom, kancing, menuLagi, sebagai, sepi, tab, tekan, tekanModal } from './bantu-jual.mjs';

await alur(async (hal) => {
  const f = hal.locator('.o_form_view');
  if (process.env.BAGIAN !== 'perubahan') { // BAGIAN=perubahan: hanya gambar 06, setelah Ratna menjadi penyetuju Pengadaan
  await sebagai(hal, 'ratna', 'Persetujuan');
  await menuLagi(hal, 'Konfigurasi', 'Kategori Persetujuan');
  await bukaBaris(hal, 'Pengadaan');
  await tab(hal, 'Approver');
  await f.getByText('Tambahkan baris').first().click();
  await hal.locator('.o_selected_row [name=user_id] input').fill('Ratna');
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'Ratna' }).first().click();
  await tenang(hal);
  await hal.locator('.o_data_row [name=required] input').first().click();
  await simpanForm(hal);
  await pastikan(hal, '.o_form_view', ['Pengadaan', 'Ratna Wijaya']);
  await foto(hal, 'persetujuan/01-penyetuju', { tanda: [[f.locator('.o_data_row').first(), 'bawah'], [f.locator('[name=approval_minimum]').first(), 'kanan']] });

  await sebagai(hal, 'fajar', 'Persetujuan');
  await foto(hal, 'persetujuan/02-kategori', { tanda: [[hal.locator('.o_kanban_record', { hasText: 'Pengadaan' }).getByText('Permintaan Baru'), 'kanan']] });
  await hal.locator('.o_kanban_record', { hasText: 'Pengadaan' }).getByText('Permintaan Baru').click();
  await hal.waitForSelector('.o_form_view');
  await sepi(hal); await tenang(hal);
  await isiKolom(hal, 'name', 'Pompa vakum untuk tim pemasangan');
  await isiKolom(hal, 'quantity', '1');
  await isiKolom(hal, 'amount', '3500000');
  await tab(hal, 'Deskripsi');
  await f.locator('[name=reason] textarea, [name=reason] .odoo-editor-editable').first().fill('Pompa lama sudah lemah. Pemasangan satu AC jadi lebih lama 30 menit.');
  await simpanForm(hal);
  console.log('BANNER', (await f.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  await foto(hal, 'persetujuan/03-permintaan', { tanda: [[f.locator('[name=name]').first(), 'dalam'], [f.locator('[name=amount]').first(), 'kanan'], [kancing(hal, 'Kirim'), 'bawah']] });
  await tekan(hal, 'Kirim');
  await pastikan(hal, '.o_form_view', ['Pengadaan', 'Pompa vakum']);
  console.log('STATUS', (await f.locator('[name=state]').first().innerText()).replace(/\s+/g, ' '));

  await sebagai(hal, 'ratna', 'Persetujuan');
  await menuLagi(hal, 'Manajer', 'Persetujuan untuk Ditinjau');
  console.log('DAFTAR', (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 500));
  await bukaBaris(hal, 'Pompa vakum');
  await foto(hal, 'persetujuan/04-putuskan', { tanda: [[kancing(hal, 'Setujui'), 'bawah'], [kancing(hal, 'Tolak'), 'bawah']] });
  await tekan(hal, 'Setujui');
  await tab(hal, 'Approver');
  await pastikan(hal, '.o_form_view', ['Disetujui']);
  await foto(hal, 'persetujuan/05-disetujui');

  }

  // Disetujui dengan perubahan: diminta 20 pasang, disetujui 12 pasang
  await sebagai(hal, 'fajar', 'Persetujuan');
  await hal.locator('.o_kanban_record', { hasText: 'Pengadaan' }).getByText('Permintaan Baru').click();
  await hal.waitForSelector('.o_form_view');
  await sepi(hal); await tenang(hal);
  await isiKolom(hal, 'name', 'Sarung tangan kerja');
  await isiKolom(hal, 'quantity', '20');
  await isiKolom(hal, 'amount', '900000');
  await simpanForm(hal);
  await tekan(hal, 'Kirim');
  await sebagai(hal, 'ratna', 'Persetujuan');
  await menuLagi(hal, 'Manajer', 'Persetujuan untuk Ditinjau');
  await bukaBaris(hal, 'Sarung tangan');
  await isiKolom(hal, 'quantity', '12');
  await isiKolom(hal, 'amount', '540000');
  await f.locator('[name=adjust_note] input').first().fill('Sisanya bulan depan');
  await tenang(hal);
  await pastikan(hal, '.o_form_view', ['Diminta', 'Disetujui', 'Setujui dengan Perubahan']);
  await foto(hal, 'persetujuan/06-dengan-perubahan', { tanda: [[f.locator('[name=adjust_html] table'), 'kanan'], [f.locator('[name=adjust_note]').first(), 'kanan'], [kancing(hal, 'Setujui dengan Perubahan'), 'bawah']] });
  await kancing(hal, 'Setujui dengan Perubahan').click();
  await tekanModal(hal, 'Ya, Setujui Permintaan');
  await pastikan(hal, '.o_form_view', ['Disetujui', 'Sisanya bulan depan']);

  if (process.env.BAGIAN === 'perubahan') return;
  await menuLagi(hal, 'Konfigurasi', 'Gerbang Persetujuan');
  await hal.locator('.o_list_button_add, .o-kanban-button-new').first().click();
  await tenang(hal);
  console.log('GERBANG', (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1200));
  await hal.screenshot({ path: `${process.env.KERJA}/gerbang.png` });
});
