// Bab "Sourcing dan biaya": memeriksa pemasok, membandingkan dua kandidat, dan memilih. Mulai dari "awal" (data 50).
import { alur, menuKiri, muatUlang, pastikan, pilih, simpanForm, tenang } from './pustaka.mjs';
import { bukaBaris, foto, gulirKe, kancing, menuLagi, sebagai, sepi, tab, tekan } from './bantu-jual.mjs';

await alur(async (hal) => {
  const f = hal.locator('.o_form_view');
  const setujui = async (teks) => {
    await sebagai(hal, 'ratna', 'Persetujuan', 'Manajer', 'Persetujuan untuk Ditinjau');
    await hal.locator('.o_kanban_record:not(.o_kanban_ghost), .o_data_row').filter({ hasText: teks }).first().click();
    await tenang(hal);
    await tekan(hal, 'Setujui');
  };
  // 1. Profil dan pemeriksaan pemasok
  await sebagai(hal, 'bayu', 'Produk Intelijen', 'Sourcing', 'Profil Pemasok');
  await hal.locator('.o_list_button_add, .o-kanban-button-new').first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await pilih(hal, 'partner_id', 'PT Udara Kering Sentosa');
  await pilih(hal, 'role_ids', 'Distributor');
  await simpanForm(hal);
  await tekan(hal, 'Mulai Tinjauan');
  await tekan(hal, 'Buka Verifikasi');
  const butir = f.locator('.o_data_row');
  for (let i = 0; i < 5; i++) {
    await butir.nth(i).locator('[name=result]').click();
    const isi = butir.nth(i).locator('[name=result]').locator('input, select').first();
    if (await isi.evaluate((e) => e.tagName) === 'SELECT') await isi.selectOption({ label: 'Sesuai' });
    else {
      await isi.click();
      await hal.locator('.o_select_menu_item, .o-dropdown--menu .o-dropdown-item').filter({ hasText: /^Sesuai$/ }).first().click();
    }
    await tenang(hal);
  }
  await simpanForm(hal);
  await pastikan(hal, '.o_form_view', '5 sesuai');
  await gulirKe(hal, f.locator('.o_field_x2many').first());
  await foto(hal, 'sourcing/01-periksa', { tanda: [[butir.first().locator('[name=result]'), 'kiri'], [kancing(hal, 'Nyatakan Lulus'), 'bawah']] });
  await tekan(hal, 'Nyatakan Lulus');
  await menuLagi(hal, 'Sourcing', 'Profil Pemasok');
  await bukaBaris(hal, 'PT Udara Kering Sentosa');
  await tekan(hal, 'Ajukan Persetujuan');
  await setujui('PT Udara Kering Sentosa');

  // 2. Biaya sampai di gudang
  await sebagai(hal, 'bayu', 'Produk Intelijen', 'Sourcing', 'Kutipan Pemasok');
  await bukaBaris(hal, 'CV Komponen Udara Prima');
  await f.locator('.o_data_row').getByRole('button', { name: 'Analisis Biaya' }).click();
  await sepi(hal);
  await f.locator('[name=qty] input').first().waitFor();
  await tenang(hal);
  await f.locator('[name=qty] input').first().fill('10');
  await hal.keyboard.press('Tab');
  await tekan(hal, 'Tambahkan baris');
  await f.locator('.o_data_row [name=label] input').first().fill('Ongkos kirim dari pabrik');
  await f.locator('.o_data_row [name=amount] input').first().fill('4000000');
  await simpanForm(hal);
  await sepi(hal);
  await tab(hal, 'Hasil');
  await pastikan(hal, '.o_form_view', ['Rp 26.000.000,00', 'Rp 30.000.000,00', 'Rp 3.000.000,00']);
  const perUnit = f.locator('[name=landed_per_unit]').first();
  await gulirKe(hal, perUnit);
  await foto(hal, 'sourcing/02-biaya', { tanda: [[perUnit, 'kanan']] });

  // KR-20 diantar pemasoknya tanpa ongkos tambahan
  await menuKiri(hal, 'Produk Intelijen');
  await menuLagi(hal, 'Sourcing', 'Kutipan Pemasok');
  await bukaBaris(hal, 'PT Udara Kering Sentosa');
  await f.locator('.o_data_row').getByRole('button', { name: 'Analisis Biaya' }).click();
  await sepi(hal);
  await f.locator('[name=qty] input').first().waitFor();
  await tenang(hal);
  await f.locator('[name=qty] input').first().fill('10');
  await hal.keyboard.press('Tab');
  await simpanForm(hal);
  await sepi(hal);

  // 3. Dua kandidat dibandingkan
  await menuKiri(hal, 'Produk Intelijen');
  await menuLagi(hal, 'Sourcing', 'Permintaan Discovery');
  await hal.locator('.o_list_button_add, .o-kanban-button-new').first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await f.locator('[name=requirement_summary] textarea').fill('Pengering Udara Ruangan\nKapasitas 20 liter per hari, listrik 220 volt');
  await simpanForm(hal);
  await tekan(hal, 'Mulai Cari');
  const daftar = hal.locator('.o-autocomplete--dropdown-menu a');
  for (const [i, kode] of ['DH-20', 'KR-20'].entries()) {
    await tekan(hal, 'Tambahkan baris');
    const baris = f.locator('.o_data_row').nth(i);
    const isi = async (kolom, teks, pilihan = teks) => {
      await baris.locator(`[name=${kolom}] input`).first().click();
      await baris.locator(`[name=${kolom}] input`).first().fill(teks);
      await daftar.filter({ hasText: pilihan }).first().click();
      await sepi(hal);
      await tenang(hal);
    };
    await isi('product_tmpl_id', kode);
    await isi('quotation_line_id', kode);
    await isi('cost_analysis_id', 'AB/', 'AB/');
  }
  await simpanForm(hal);
  await sepi(hal);
  await pastikan(hal, '.o_form_view', ['Rp 3.000.000,00', 'Rp 2.900.000,00']);
  await hal.setViewportSize({ width: 1500, height: 800 }); // tabel perbandingan lebar; di layar kecil teksnya terpotong
  await tenang(hal);
  const lebar = (kolom) => f.locator('.o_data_row').filter({ hasText: 'DH-20' }).locator(`[name=${kolom}]`).first();
  await foto(hal, 'sourcing/03-banding', { potong: { x: 76, y: 110, width: 1424, height: 540 }, tanda: [[lebar('landed_per_unit'), 'bawah'], [lebar('lead_time_days'), 'bawah'], [lebar('warranty_months'), 'bawah']] });
  await hal.setViewportSize({ width: 1280, height: 800 });
  await tekan(hal, 'Kandidat Ditemukan');
  await muatUlang(hal);
  await tekan(hal, 'Mulai Verifikasi Teknis');
  if (await hal.locator('.modal').count()) await kancing(hal, 'Ok', '.modal').click();
  await sepi(hal);
  await muatUlang(hal);
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k0.png` });
  await pastikan(hal, '.o_form_view', 'Menunggu');

  // 4. Fajar memastikan barangnya cocok
  await sebagai(hal, 'fajar', 'Produk Intelijen', 'Produk', 'Verifikasi Teknis');
  await hal.locator('.o_group_header').filter({ hasText: 'Teknis (produk)' }).click(); // daftarnya terkelompok menurut jenis
  await sepi(hal);
  await bukaBaris(hal, 'KR-20');
  await f.locator('div[name=notes] textarea').fill('Kapasitas 20 liter per hari dan listrik 220 volt sesuai permintaan.');
  await tekan(hal, 'Nyatakan Lulus');

  // 5. Bayu memilih dan menutup pencarian
  await sebagai(hal, 'bayu', 'Produk Intelijen', 'Sourcing', 'Permintaan Discovery');
  await hal.getByText('DSC-0001').first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await hal.setViewportSize({ width: 1500, height: 800 });
  await tenang(hal);
  await f.locator('.o_data_row').filter({ hasText: 'KR-20' }).getByRole('button', { name: 'Pilih', exact: true }).click();
  await sepi(hal);
  await hal.setViewportSize({ width: 1280, height: 800 });
  await tenang(hal);
  const hasil = f.locator('[name=resolution]').first();
  await hasil.locator('input, select').first().click();
  if (await hasil.locator('select').count()) await hasil.locator('select').selectOption({ label: 'Alternatif ditemukan' });
  else await hal.locator('.o_select_menu_item, .o-dropdown--menu .o-dropdown-item').filter({ hasText: 'Alternatif ditemukan' }).first().click();
  await simpanForm(hal);
  await gulirKe(hal, hasil);
  await foto(hal, 'sourcing/04-pilih', { tanda: [[hasil, 'dalam'], [kancing(hal, 'Selesaikan'), 'bawah']] });
  await kancing(hal, 'Selesaikan').click();
  await hal.locator('.modal').getByRole('button', { name: 'Ok' }).click();
  await sepi(hal);
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', '[KR-20] Dehumidifier KR-20');
  await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/k1.png` });
});
