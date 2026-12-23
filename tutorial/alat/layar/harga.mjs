// Studi kasus 2: harga pemasok, biaya, harga jual, dan verifikasi AC. Mulai dari titik simpan "prospek".
import { alur, baru, ciutkanSidebar, keluar, masuk, menuAtas, menuKiri, muatUlang, pastikan, pilih, potret, simpanForm, tenang, tombol } from './pustaka.mjs';

const KUTIPAN = `Harga berlaku sampai 31 Januari 2027
AC Split 1 PK (kode: AC-1PK) Rp 3.200.000/unit, garansi 12 bulan, pengiriman 3 hari`;

await alur(async (hal) => {
  const sebagai = async (siapa, aplikasi, ...menu) => {
    await keluar(hal);
    await masuk(hal, siapa);
    await ciutkanSidebar(hal);
    await menuKiri(hal, aplikasi);
    if (menu.length) await menuAtas(hal, ...menu);
  };
  const setujui = async (siapa, judul, gambar) => {
    await sebagai(siapa, 'Persetujuan', 'Manajer', 'Persetujuan untuk Ditinjau');
    await hal.locator('.o_data_row', { hasText: judul }).locator('td.o_data_cell').nth(1).click();
    await tombol(hal, 'Setujui').waitFor();
    await tenang(hal);
    await potret(hal, gambar, { tanda: [[tombol(hal, 'Setujui'), 'bawah']] });
    await tombol(hal, 'Setujui').click();
    await tombol(hal, 'Setujui').waitFor({ state: 'detached' });
    await tenang(hal);
  };

  // Bayu mencatat harga pemasok dan menghitung biayanya
  await sebagai('bayu', 'Produk Intelijen', 'Sourcing', 'Kutipan Pemasok');
  await baru(hal);
  await pilih(hal, 'partner_id', 'PT Dingin Makmur');
  const form = hal.locator('.o_form_view');
  await form.locator('textarea').first().fill(KUTIPAN);
  await form.locator('button').filter({ hasText: 'Baca Teks' }).first().click();
  const terapkan = form.getByRole('button', { name: 'Terapkan', exact: true });
  await terapkan.waitFor();
  await tenang(hal);
  await pastikan(hal, '.o_form_view', ['2027-01-31', 'AC-1PK', '3200000']);
  await potret(hal, 'harga/01-kutipan', { tanda: [[hal.locator('div[name=partner_id]').first(), 'kanan'], [form.locator('textarea').first()], [terapkan, 'bawah']] });
  await terapkan.click();
  await tombol(hal, 'Verifikasi').waitFor();
  await hal.locator('.o_data_row').getByText('AC-1PK').first().waitFor(); // baris harga menyusul setelah simpan
  await tenang(hal);
  await tombol(hal, 'Verifikasi').click();
  await tombol(hal, 'Buat Revisi').waitFor();
  await tenang(hal);
  await hal.locator('.o_data_row').getByRole('button', { name: 'Analisis Biaya' }).click();
  await tombol(hal, 'Ajukan ke Finance').waitFor();
  await tenang(hal);
  await hal.getByRole('tab', { name: 'Hasil' }).click();
  await tenang(hal);
  await pastikan(hal, '.o_form_view', 'Rp 3.200.000,00');
  await hal.locator('div[name=landed_per_unit]').first().evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await hal.locator('.o_notification').first().waitFor({ state: 'detached' });
  await potret(hal, 'harga/02-biaya', { tanda: [[hal.locator('div[name=landed_per_unit]').first(), 'kanan'], [tombol(hal, 'Ajukan ke Finance'), 'bawah']] });
  await tombol(hal, 'Ajukan ke Finance').click();
  await tombol(hal, 'Buka Persetujuan').waitFor();

  await setujui('maya', 'AB/2026/0001', 'harga/03-setuju-biaya');

  // Bayu mengusulkan harga jual
  await sebagai('bayu', 'Produk Intelijen', 'Sourcing', 'Analisis Biaya');
  await hal.locator('.o_data_row').first().locator('td.o_data_cell').nth(1).click();
  await tombol(hal, 'Pakai di Versi Penawaran').click();
  const jendela = hal.locator('.modal');
  await jendela.locator('[name=selling_price] input').fill('4000000');
  await jendela.getByRole('button', { name: 'Buat Versi Draf' }).click();
  await tombol(hal, 'Ajukan Persetujuan').waitFor();
  await tenang(hal);
  await pastikan(hal, '.o_form_view', ['Rp 800.000,00', '20,00']);
  await hal.locator('div[name=margin_pct]').first().evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await potret(hal, 'harga/04-versi', { tanda: [[tombol(hal, 'Ajukan Persetujuan'), 'bawah'], [hal.locator('div[name=margin_pct]').first(), 'kanan']] });
  await tombol(hal, 'Ajukan Persetujuan').click();
  await tombol(hal, 'Buka Persetujuan').waitFor();

  await setujui('ratna', 'Harga jual: AC Split 1 PK', 'harga/05-setuju-harga');

  // Fajar memastikan produknya memang cocok
  await sebagai('fajar', 'Produk Intelijen', 'Produk', 'Verifikasi Teknis');
  await baru(hal);
  await pilih(hal, 'product_tmpl_id', 'AC Split');
  await hal.locator('div[name=notes] textarea').fill('Daya 1 PK dan kebutuhan listriknya cocok untuk ruang klinik.');
  await simpanForm(hal);
  await potret(hal, 'harga/06-verifikasi', { tanda: [[tombol(hal, 'Nyatakan Lulus'), 'bawah']] });
  await tombol(hal, 'Nyatakan Lulus').click();
  await tombol(hal, 'Nyatakan Lulus').waitFor({ state: 'detached' });
  await tenang(hal);

  // Dimas melihat hasilnya
  await sebagai('dimas', 'Produk Intelijen');
  await hal.locator('.o_kanban_record:not(.o_kanban_ghost)').filter({ hasText: 'Klinik' }).first().click();
  await tenang(hal);
  await hal.locator('.o_form_view .o_data_row').filter({ hasText: 'AC Split' }).locator('td').nth(1).click();
  await jendela.waitFor();
  await tenang(hal);
  await jendela.getByRole('button', { name: 'Perbarui Status' }).click();
  await jendela.getByText('Siap Ditawarkan').waitFor();
  await tenang(hal);
  await pastikan(hal, '.modal', ['Siap Ditawarkan', 'Batas mengikuti harga jual yang sudah disetujui (Rp 4.000.000,00).']);
  await potret(hal, 'harga/07-siap', { tanda: [[jendela.getByText('Siap Ditawarkan'), 'kanan'], [jendela.getByText('Rp 4.000.000,00', { exact: true }).first(), 'dalam']] });
  await jendela.getByRole('button', { name: 'Simpan', exact: true }).first().click();
  await tenang(hal);
});
