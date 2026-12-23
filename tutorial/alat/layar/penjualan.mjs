// Bab "Penawaran dan pesanan": Dimas menawarkan AC dan pembersih udara ke PT Klinik Sehat Bersama.
import { ALAMAT, buka, ciutkanSidebar, masuk, pastikan, potret, tenang } from './pustaka.mjs';

const { browser, hal, galat } = await buka();
const tombol = (nama) => hal.locator('.o_form_view').getByRole('button', { name: nama, exact: true }).first();
const baris = (n) => hal.locator('.o_field_x2many .o_data_row').nth(n);
try {
  await masuk(hal, 'dimas');
  await hal.locator('.ck-nav').getByText('Penjualan', { exact: true }).click();
  await tenang(hal);
  await potret(hal, 'penjualan/01-daftar', {
    tanda: [[hal.locator('.ck-nav').getByText('Penjualan', { exact: true }), 'kanan'], ['.o_list_button_add, .o_control_panel button:has-text("Baru")', 'atas']],
  });

  await ciutkanSidebar(hal);
  await hal.locator('.o_control_panel').getByRole('button', { name: 'Baru' }).click();
  await tenang(hal);
  const pelanggan = hal.locator('div[name=partner_id] input').first();
  await pelanggan.fill('klinik');
  await hal.waitForTimeout(900);
  await potret(hal, 'penjualan/02-pelanggan', { tanda: [[pelanggan]] });
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'PT Klinik Sehat Bersama' }).first().click();
  await tenang(hal);

  const produk = [['AC Split', '4'], ['Pembersih', '10', '5'], ['Jasa Pemasangan', '4']];
  for (const [n, [cari, jumlah, diskon]] of produk.entries()) {
    await hal.getByText('Tambahkan Baris', { exact: true }).first().click();
    // Mengetik sebelum baris barunya siap membuat teksnya hilang.
    await hal.waitForFunction((n) => {
      const b = document.querySelectorAll('.o_field_x2many .o_data_row');
      return b.length === n + 1 && b[n].classList.contains('o_selected_row') && b[n].contains(document.activeElement);
    }, n);
    await hal.locator('.o_selected_row td.o_data_cell input').first().pressSequentially(cari, { delay: 30 });
    await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: cari }).first().click();
    await tenang(hal);
    await hal.locator('.o_selected_row [name=product_uom_qty] input').fill(jumlah);
    if (diskon) await hal.locator('.o_selected_row [name=discount] input').fill(diskon);
    await hal.keyboard.press('Tab');
    await tenang(hal);
  }
  await hal.locator('.o_form_button_save').click();
  await tenang(hal);
  await pastikan(hal, '.o_form_view', ['S00002', '16.000.000', '23.750.000', '1.000.000', '40.750.000,00', '4.482.500,00', '45.232.500,00']);
  await hal.reload();
  await hal.waitForSelector('.o_form_view .o_data_row');
  await tenang(hal);
  // Gulir sampai baris produk dan totalnya tampil bersama.
  await hal.locator('.o_form_view .nav-tabs').first().evaluate((el) => {
    let g = el; while (g && !(g.scrollHeight > g.clientHeight + 5 && /auto|scroll/.test(getComputedStyle(g).overflowY))) g = g.parentElement;
    g.scrollTop += el.getBoundingClientRect().top - 180;
  });
  await hal.waitForTimeout(300);
  await potret(hal, 'penjualan/03-baris', { tanda: [
    [hal.getByText('Tambahkan Baris', { exact: true }).first()],
    [baris(1).locator('[data-field-name=product_uom_qty]')], [baris(1).locator('[data-field-name=discount], [name=discount]').first()], ['[name=tax_totals]']] });

  await hal.reload();
  await hal.waitForSelector('.o_form_view .o_data_row');
  await tenang(hal);
  await potret(hal, 'penjualan/04-siap-kirim', { tanda: [['.o_clickerp_guide', 'dalam'], [tombol('Kirim'), 'bawah'], [tombol('Konfirmasi'), 'bawah']] });

  await tombol('Kirim').click();
  await hal.waitForSelector('.modal .modal-footer', { timeout: 30000 });
  await tenang(hal);
  await hal.locator('.modal').getByText('.pdf').first().scrollIntoViewIfNeeded(); // lampiran ada di bawah batas jendela
  await hal.locator('.modal .modal-body').evaluate((el) => { el.scrollTop = el.scrollHeight; });
  await hal.waitForTimeout(300);
  await pastikan(hal, '.modal', ['PT Klinik Sehat Bersama', '45.232.500,00', '.pdf']);
  await potret(hal, 'penjualan/05-kirim', { tanda: [[hal.locator('.modal').getByRole('button', { name: 'Kirim', exact: true }), 'atas']] });
  await hal.locator('.modal').getByRole('button', { name: 'Kirim', exact: true }).click();
  await hal.waitForSelector('.modal', { state: 'detached', timeout: 30000 });
  await tenang(hal);
  await pastikan(hal, '.o_statusbar_status [aria-checked=true]', 'Penawaran Terkirim');

  await tombol('Konfirmasi').click();
  await hal.waitForFunction(() => /Pengiriman/.test(document.querySelector('.o_control_panel')?.innerText ?? ''), null, { timeout: 20000 });
  await hal.reload();
  await hal.waitForSelector('.o_form_view .o_data_row');
  await tenang(hal);
  await pastikan(hal, '.o_form_view', ['Buat Faktur', 'Order Penjualan', '45.232.500,00']);
  await potret(hal, 'penjualan/06-pesanan', { tanda: [[hal.locator('.o_control_panel, .o_form_view').getByRole('button', { name: /Pengiriman/ }).first(), 'kanan'], ['.o_statusbar_status']] });
  console.log('galat peramban:', galat.length ? galat : 'tidak ada');
} catch (e) {
  await hal.screenshot({ path: '/tmp/gagal.png' });
  throw e;
} finally {
  await browser.close();
}
