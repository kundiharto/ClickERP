// Studi kasus 10: gaji, perjalanan dinas yang perlu disetujui, dan dokumen. Mulai dari titik simpan "dipajaki".
import sharp from 'sharp';
import { alur, ciutkanSidebar, keluar, masuk, menuAtas, menuKiri, pastikan, pilih, potret, tenang, tombol } from './pustaka.mjs';

/** Isian tanggal tampil sebagai tombol sampai diklik. */
async function tanggal(hal, wadah, kolom, nilai) {
  await wadah.locator(`[name=${kolom}]`).locator('button, input').first().click();
  await wadah.locator(`[name=${kolom}] input`).first().fill(nilai);
  await hal.keyboard.press('Enter');
  await tenang(hal);
}

await alur(async (hal) => {
  // Nina menghitung gaji
  await masuk(hal, 'nina');
  await ciutkanSidebar(hal);
  await menuKiri(hal, 'Payroll');
  await menuAtas(hal, 'Slip Gaji', 'Mulai Pay Run');
  const jendela = hal.locator('.modal').last();
  await pilih(hal, 'struct_id', 'Gaji Bulanan', 'Gaji Bulanan Indonesia');
  await tanggal(hal, jendela, 'date_start', '01/11/2026');
  await tanggal(hal, jendela, 'date_end', '30/11/2026');
  await potret(hal, 'tim/01-periode', { tanda: [[hal.locator('.modal div[name=struct_id]'), 'dalam'], [hal.locator('.modal [name=date_start]').first(), 'bawah'], [jendela.getByRole('button', { name: 'Lanjutkan' }), 'bawah']] });
  await jendela.getByRole('button', { name: 'Lanjutkan' }).click();
  await hal.locator('.o_list_view .o_data_row').nth(7).waitFor();
  await tenang(hal);
  await pastikan(hal, '.o_list_view', ['Rp 68.150.526,00', 'Rp 58.165.446,00']);
  await potret(hal, 'tim/02-slip');
  await hal.locator('.o_data_row', { hasText: 'Wulan' }).locator('td.o_data_cell').nth(1).click();
  await hal.locator('.o_form_view').waitFor();
  await tenang(hal);
  await hal.getByRole('tab', { name: 'Perhitungan Gaji' }).click();
  await tenang(hal);
  console.log('SLIP', (await hal.locator('.o_form_view').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1800));
  await potret(hal, 'tim/03-slip-wulan');
  await menuAtas(hal, 'Slip Gaji', 'Pay Run');
  const kartu = hal.locator('.o_kanban_record', { hasText: 'November 2026' });
  await potret(hal, 'tim/04-pay-run', { tanda: [[kartu.getByText('Validasi'), 'bawah']] });
  await kartu.getByText('Validasi').click();
  await kartu.getByText('Bayar').waitFor();
  await kartu.getByText('Bayar').click();
  await jendela.getByRole('button', { name: 'Bayar', exact: true }).waitFor();
  await potret(hal, 'tim/05-bayar', { tanda: [[jendela.getByRole('button', { name: 'Bayar', exact: true }), 'bawah']] });
  await jendela.getByRole('button', { name: 'Bayar', exact: true }).click();
  await jendela.waitFor({ state: 'hidden' });
  await tenang(hal);
  await pastikan(hal, '.o_kanban_view', 'Dibayar');

  // Fajar mengajukan perjalanan dinas
  await keluar(hal);
  await masuk(hal, 'fajar');
  await ciutkanSidebar(hal);
  await menuKiri(hal, 'Persetujuan');
  await hal.locator('.o_kanban_record', { hasText: 'Perjalanan Dinas' }).getByText('Permintaan Baru').click();
  await tombol(hal, 'Kirim').waitFor();
  const form = hal.locator('.o_form_view');
  await form.locator('div[name=name] input').first().fill('Kunjungan ke calon pelanggan di Cimahi');
  await tanggal(hal, form, 'date_start', '05/01/2027 08:00:00');
  await tanggal(hal, form, 'date_end', '05/01/2027 17:00:00');
  await form.locator('div[name=location] input').fill('Cimahi');
  await tenang(hal);
  await potret(hal, 'tim/06-ajukan', { tanda: [[form.locator('div[name=name]').first(), 'dalam'], [form.locator('[name=date_start]').first(), 'bawah'], [form.locator('div[name=location]').first(), 'dalam'], [tombol(hal, 'Kirim'), 'bawah']] });
  await tombol(hal, 'Kirim').click();
  await tombol(hal, 'Kirim').waitFor({ state: 'hidden' });
  await tenang(hal);

  await keluar(hal);
  await masuk(hal, 'ratna');
  await ciutkanSidebar(hal);
  await menuKiri(hal, 'Persetujuan');
  await menuAtas(hal, 'Manajer', 'Persetujuan untuk Ditinjau');
  await hal.getByText('Kunjungan ke calon pelanggan di Cimahi').first().click();
  await tombol(hal, 'Setujui').waitFor();
  await tenang(hal);
  await potret(hal, 'tim/07-setujui', { tanda: [[tombol(hal, 'Setujui'), 'bawah'], [tombol(hal, 'Tolak'), 'bawah']] });
  await tombol(hal, 'Setujui').click();
  await tombol(hal, 'Setujui').waitFor({ state: 'hidden' });

  // Fajar menyimpan berita acara
  await keluar(hal);
  await masuk(hal, 'fajar');
  await ciutkanSidebar(hal);
  await menuKiri(hal, 'Dokumen');
  await menuAtas(hal, 'Unggah');
  await jendela.waitFor();
  await tenang(hal);
  const gambar = await sharp(Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="800" height="1000"><rect width="800" height="1000" fill="#fff"/>
    <g font-family="Helvetica" fill="#222"><text x="80" y="130" font-size="38" font-weight="700">Berita Acara Serah Terima</text>
    <text x="80" y="200" font-size="24">Pemasangan 4 AC Split 1 PK</text><text x="80" y="245" font-size="24">PT Klinik Sehat Bersama, Bandung</text>
    <text x="80" y="330" font-size="24">Pesanan: S00002</text><text x="80" y="375" font-size="24">Diterima oleh: Laras Anggraini</text></g></svg>`)).png().toBuffer();
  await jendela.locator('input[type=file]').first().setInputFiles({ name: 'Berita acara klinik S00002.png', mimeType: 'image/png', buffer: gambar });
  await tenang(hal);
  console.log('UNGGAH', (await jendela.innerText()).replace(/\s*\n+\s*/g, ' | '));
  await potret(hal, 'tim/08-unggah', { tanda: [[hal.locator('.modal div[name=folder_id]'), 'dalam'], [jendela.getByRole('button', { name: 'Unggah', exact: true }), 'bawah']] });
  await jendela.getByRole('button', { name: 'Unggah', exact: true }).click();
  await jendela.waitFor({ state: 'hidden' });
  await tenang(hal);
  await potret(hal, 'tim/09-dokumen');
});
