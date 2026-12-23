// Bab "Inquiry dan kelayakan produk": permintaan CV Kopi Sudut Kota, satu barang siap dan satu belum pernah dijual. Mulai dari "awal".
import { alur, baru, menuKiri, muatUlang, pastikan, tenang } from './pustaka.mjs';
import { bukaBaris, diModal, foto, gulirKe, kancing, menuLagi, sebagai, tekan, tekanModal } from './bantu-jual.mjs';

const PESAN = `Selamat siang, saya dari CV Kopi Sudut Kota.
Email: pemilik@kopisudut.example.com
Kami butuh:
1 unit AC Split 1 PK
2 unit Pengering Udara Ruangan
Terima kasih.`;

await alur(async (hal) => {
  await sebagai(hal, 'dimas', 'Produk Intelijen');
  await baru(hal);
  const form = hal.locator('.o_form_view');
  await form.locator('textarea').first().fill(PESAN);
  await tekan(hal, 'Baca Teks');
  await form.getByText('Hasil bacaan').waitFor();
  await pastikan(hal, '.o_form_view', ['pemilik@kopisudut.example.com', 'CV Kopi Sudut Kota', 'Pengering Udara Ruangan']);
  await tekan(hal, 'Terapkan');
  await muatUlang(hal);
  await tekan(hal, 'Cocokkan Produk');
  await muatUlang(hal);
  const baris = (teks) => form.locator('.o_data_row').filter({ hasText: teks });
  const jendela = hal.locator('.modal');
  await pastikan(hal, '.o_form_view', ['INQ-0002', 'Belum Diputuskan', 'Belum Ada Produk']);
  await gulirKe(hal, baris('AC Split'));
  await foto(hal, 'inquiry/01-kebutuhan', { tanda: [[baris('AC Split').locator('[name=next_action]'), 'kiri'], [baris('Pengering').locator('[name=next_action]'), 'kiri']] });

  await baris('AC Split').locator('td').nth(1).click();
  await jendela.waitFor();
  await tenang(hal);
  await tekan(hal, 'Pilih', '.modal');
  await jendela.getByText('Rp 4.000.000,00', { exact: true }).first().waitFor();
  await tenang(hal);
  await pastikan(hal, '.modal', ['Siap Ditawarkan', 'Bersyarat', 'Minta konfirmasi stok ke pemasok.']);
  await foto(hal, 'inquiry/02-kelayakan', { tanda: [[jendela.locator('[name=match_status]').first(), 'kanan'], [jendela.locator('[name=eligibility_status]').first(), 'kanan'], [jendela.locator('[name=next_action]').first(), 'kanan']] });
  await tekanModal(hal, 'Simpan');

  await baris('Pengering').locator('td').nth(1).click();
  await jendela.waitFor();
  await tenang(hal);
  await tekan(hal, 'Minta Discovery', '.modal');
  await jendela.getByText('Tugas Discovery').waitFor();
  await tenang(hal);
  await foto(hal, 'inquiry/03-discovery', { tanda: [[jendela.locator('[name=match_status]').first(), 'kanan'], [jendela.locator('[name=discovery_task_id]').first(), 'kanan']] });
  await tekanModal(hal, 'Simpan');
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', ['Mencari Sumber', 'Siap Ditawarkan']);
  await foto(hal, 'inquiry/04-inquiry', { tanda: [[kancing(hal, 'Penawaran Cepat'), 'atas'], ['.o_statusbar_status', 'bawah']] });
  await tekan(hal, 'Penawaran Cepat');
  await pastikan(hal, '.o_form_view', ['S00003', 'Jl. Contoh Kuliner No. 3', '4.324.000,00', '4.799.640,00']);

  await menuKiri(hal, 'Produk Intelijen');
  await menuLagi(hal, 'Inquiry', 'Permintaan Tak Terpenuhi');
  await hal.locator('.o_group_header').first().click();
  await tenang(hal);
  await pastikan(hal, '.o_list_view', ['Pengering Udara Ruangan', 'CV Kopi Sudut Kota', 'Studio Arsip Lestari']);
  await foto(hal, 'inquiry/05-tak-terpenuhi', { potong: { x: 0, y: 0, width: 1280, height: 420 }, tanda: [['.o_group_header', 'dalam']] });
  await menuLagi(hal, 'Produk', 'Produk & Kelayakan');
  await bukaBaris(hal, 'AC Split 1 PK');
  await tekan(hal, 'Periksa Kelayakan');
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k1.png` });
  await pastikan(hal, '.o_notification', 'Bersyarat');
});
