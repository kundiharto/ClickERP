// Gambar Pusat Panduan untuk kirim langsung, kartu garansi, pinjaman demo, dan proyek pasar. Datanya dari alat/data/78_panduan_unit.py.
import { alur } from './pustaka.mjs';
import { beres, buka, foto, kancing, klik, nomor, semua } from './bantu-panduan.mjs';

await alur(async (hal) => {
  await semua(hal, {
    'SLB-L2-05': async () => {
      await buka(hal, 'dimas', `sales/${nomor.g_langsung}`);
      const kolom = hal.locator('.o_field_widget[name=order_line] th[data-name=direct_ship]');
      if (!(await kolom.count())) {
        await hal.locator('.o_field_widget[name=order_line] .o_optional_columns button').first().click();
        await hal.locator('.o_optional_columns_dropdown .o-dropdown-item', { hasText: 'Kirim Langsung' }).first().click();
        await kolom.waitFor({ timeout: 5000 });
        await hal.keyboard.press('Escape');
        await beres(hal);
      }
      const baris = hal.locator('.o_field_widget[name=order_line] .o_data_row').first();
      await baris.evaluate((b) => b.scrollIntoView({ block: 'center' }));
      await foto(hal, 'kirim-langsung', [[kolom, 'atas']]);
      await buka(hal, 'bayu', `action-purchase.purchase_form_action/${nomor.g_langsung_po}`);
      await klik(hal, 'Kiriman ke Pelanggan');
      await foto(hal, 'kiriman-ke-pelanggan', [[hal.locator('.modal [name=waybill]').first(), 'kanan'], [kancing(hal, 'Baru Dikirim'), 'atas'], [kancing(hal, 'Sudah Diterima Pelanggan'), 'atas']]);
    },
    'SLB-L2-06': async () => {
      await buka(hal, 'dimas', `action-clickerp_warranty.action_warranty/${nomor.g_kartu}`);
      await foto(hal, 'kartu-garansi', [[kancing(hal, 'Tawarkan Perpanjangan'), 'bawah'], [kancing(hal, 'Tidak Diperpanjang'), 'kanan']]);
    },
    'SLB-L3-05': async () => {
      await buka(hal, 'dimas', `action-clickerp_demo_loan.action_loan/${nomor.g_pinjam}`);
      await foto(hal, 'pinjaman-demo', [[kancing(hal, 'Unit Kembali'), 'bawah'], [kancing(hal, 'Jadi Dibeli'), 'bawah']]);
    },
    'SLP-L2-03': async () => {
      await buka(hal, 'dimas', `action-clickerp_market_project.action_project/${nomor.g_proyek_baru}`);
      const tab = hal.getByRole('tab', { name: 'Bukti', exact: true });
      await tab.click();
      await beres(hal);
      await tab.evaluate((b) => { b.style.scrollMarginTop = '260px'; b.scrollIntoView({ block: 'start' }); });
      await foto(hal, 'proyek-bukti', [[kancing(hal, 'Ajukan Pemeriksaan'), 'bawah']]);
      await buka(hal, 'intan', `action-clickerp_pi_inquiry.action_pi_inquiry/${nomor.g_inquiry_proyek}`);
      await foto(hal, 'permintaan-dari-proyek', [[kancing(hal, 'Termasuk Proyek Itu'), 'bawah'], [kancing(hal, 'Bukan'), 'kanan']]);
    },
  });
});
