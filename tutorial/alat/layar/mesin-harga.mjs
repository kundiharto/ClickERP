// Bab "Mesin harga": tiga harga, asal angkanya, dan persetujuan harga di bawah batas. Mulai dari "awal".
import { alur, pastikan, tenang } from './pustaka.mjs';
import { bukaBaris, foto, gulirKe, kancing, sebagai, sepi, tekan, tekanModal } from './bantu-jual.mjs';

await alur(async (hal) => {
  const jendela = hal.locator('.modal').first();
  const bukaAC = async () => {
    await hal.locator('.o_form_view .o_data_row').filter({ hasText: 'AC Split' }).locator('td').nth(1).click();
    await jendela.waitFor();
    await sepi(hal);
    await jendela.getByText('Dari mana harga ini?').waitFor();
    await tenang(hal);
  };
  const kotak = (nama) => jendela.locator('.o_field_widget, div').filter({ hasText: new RegExp(`^${nama}`) }).getByText(nama, { exact: true }).last();
  const kartu = (nama) => kotak(nama).locator('xpath=..');
  const inquiry = async () => {
    await sebagai(hal, 'dimas', 'Produk Intelijen');
    await hal.getByText('INQ-0001').first().click();
    await hal.waitForSelector('.o_form_view');
    await tenang(hal);
  };
  await inquiry();
  await bukaAC();
  await pastikan(hal, '.modal', ['Rp 4.000.000,00', 'Rp 4.384.000,00', 'Rp 4.823.000,00', 'Termin 30 hari', '1 dari minimal 3 pelanggan']);
  await gulirKe(hal, kotak('Lantai'), 'start');
  await hal.locator('.modal-body').first().evaluate((e) => e.scrollBy(0, -90));
  await foto(hal, 'mesin-harga/01-tiga-harga', { tanda: [[kartu('Lantai'), 'dalam'], [kartu('Rekomendasi'), 'dalam'], [kartu('Daftar'), 'dalam'], [jendela.getByText('Dari mana harga ini?'), 'kanan']] });

  // Harga di bawah batas: disimpan dulu, baru diajukan.
  await jendela.locator('[name=selected_unit_price] input').fill('3900000');
  await hal.keyboard.press('Tab');
  await jendela.getByText('Perlu Persetujuan').waitFor();
  await tekanModal(hal, 'Simpan');
  await hal.locator('.o_form_button_save').click();
  await sepi(hal);
  await tenang(hal);
  await bukaAC();
  const ajukan = jendela.getByRole('button', { name: 'Ajukan Override Approval' });
  await gulirKe(hal, ajukan);
  await foto(hal, 'mesin-harga/02-di-bawah-batas', { tanda: [[jendela.getByText('Perlu Persetujuan').first(), 'kanan'], [ajukan, 'kanan']] });
  await ajukan.click();
  await hal.locator('#o_override_reason').selectOption({ label: 'Pelanggan atau proyek strategis' });
  await hal.locator('#o_override_note').fill('Klinik akan membuka dua cabang tahun depan.');
  await tenang(hal);
  const kirim = hal.getByRole('button', { name: 'Kirim Pengajuan' });
  await foto(hal, 'mesin-harga/03-ajukan', { tanda: [['#o_override_reason', 'kiri'], ['#o_override_note', 'kiri'], [kirim, 'kiri']] });
  await kirim.click();
  await sepi(hal);
  await tenang(hal);

  await sebagai(hal, 'ratna', 'Produk Intelijen', 'Komersial', 'Override Harga');
  await bukaBaris(hal, 'AC Split 1 PK');
  await pastikan(hal, '.o_form_view', ['Rp 3.900.000,00', 'Rp 4.000.000,00', 'Sampai 5% di bawah batas']);
  await gulirKe(hal, hal.locator('.o_form_view [name=projected_margin_pct]').first());
  await foto(hal, 'mesin-harga/04-putuskan', { tanda: [[kancing(hal, 'Setujui'), 'bawah'], [hal.locator('.o_form_view [name=projected_margin_pct]').first(), 'kanan']] });
  await tekan(hal, 'Setujui');
  await sepi(hal);
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k1.png` });
  await inquiry();
  await bukaAC();
  await pastikan(hal, '.modal', 'Override Disetujui');
});
