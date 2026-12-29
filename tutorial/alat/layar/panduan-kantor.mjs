// Gambar Pusat Panduan untuk Finance, Pembelian, Gudang, Mutu, dan Produksi. Datanya dari alat/data/73_panduan_kantor.py.
import { alur } from './pustaka.mjs';
import { beres, buka, foto, kancing, klik, nomor, semua } from './bantu-panduan.mjs';

await alur(async (hal) => {
  await semua(hal, {
    'FIN-L1-06': async () => {
      await buka(hal, 'maya', 'kas-kecil');
      await foto(hal, 'kas-kecil', [[kancing(hal, 'Catat Pengeluaran'), 'bawah'], [kancing(hal, 'Isi Ulang'), 'bawah'], [kancing(hal, 'Hitung Laci'), 'bawah']]);
    },
    'FIN-L2-06': async () => {
      await buka(hal, 'maya', `customer-invoices/${nomor.g_faktur_dinas}`);
      await foto(hal, 'faktur-pemungut-ppn');
    },
    'FIN-L2-07': async () => {
      await buka(hal, 'maya', `vendor-bills/${nomor.g_dp_akhir}`);
      const tambah = hal.locator('.o_form_view').getByText('Tambah', { exact: true }).first();
      await tambah.scrollIntoViewIfNeeded(); await beres(hal);
      await foto(hal, 'dp-pemasok', [[tambah, 'kiri']]);
    },
    'FIN-L2-08': async () => {
      await buka(hal, 'maya', `vendor-bills/${nomor.g_baca}`);
      await foto(hal, 'baca-tagihan', [[kancing(hal, 'Digitalisasi Dokumen'), 'bawah']]);
    },
    'FIN-L3-01': async () => {
      await buka(hal, 'maya', `vendor-bills/${nomor.g_tagihan_ganda}`);
      await foto(hal, 'tagihan-ganda');
    },
    'FIN-L3-02': async () => {
      await buka(hal, 'maya', 'action-clickerp_bank_reconcile.action_clickerp_bank_matching');
      await hal.getByText('Bank Dolar', { exact: false }).first().click(); await beres(hal);
      await klik(hal, 'Rekonsiliasi');
      await hal.locator('.o_action_manager input[type=checkbox]:visible').last().click();
      await foto(hal, 'rekonsiliasi-dolar');
    },
    'FIN-L3-07': async () => {
      await buka(hal, 'maya', 'customer-invoices/1');
      await klik(hal, 'Kembalikan ke Draf');
      await foto(hal, 'faktur-pajak-salah');
    },
    'FIN-L3-08': async () => {
      await buka(hal, 'maya', 'action-clickerp_bank_reconcile.action_clickerp_bank_matching');
      await klik(hal, 'Temukan Transaksi Duplikat');
      const jurnal = hal.locator('.modal [name=journal_id] input').first();
      if (await jurnal.count()) { await jurnal.fill('Bank'); await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'Bank' }).first().click(); await beres(hal); }
      const awal = hal.locator('.modal [name^=date] input').first();
      if (await awal.count()) { await awal.fill('01/12/2026'); await hal.keyboard.press('Tab'); await beres(hal); }
      await klik(hal, 'Cari');
      await foto(hal, 'mutasi-ganda');
    },
    'FIN-L4-06': async () => {
      await buka(hal, 'ratna', 'prakiraan-arus-kas');
      await foto(hal, 'prakiraan-arus-kas');
    },
    'PUR-L2-05': async () => {
      await buka(hal, 'wulan', 'action-clickerp_pi_core.action_pi_validity');
      await foto(hal, 'masa-berlaku');
    },
    'GDG-L2-02': async () => {
      await buka(hal, 'bayu', `action-stock.action_picking_tree_all/${nomor.g_pindah}`);
      await foto(hal, 'pindah-rak', [[kancing(hal, 'Validasi'), 'bawah']]);
    },
    'QCK-L3-02': async () => {
      await buka(hal, 'agus', `action-stock.action_picking_tree_all/${nomor.g_ukur_seri}`);
      await hal.getByRole('button', { name: /Mutu Tertunda/ }).first().click();
      await foto(hal, 'ukur-unit-berseri');
    },
    'QCK-L4-01': async () => {
      await buka(hal, 'ratna', 'action-clickerp_calibration.action_standard_equipment');
      await foto(hal, 'alat-standar');
    },
    'GDG-L3-02': async () => {
      await buka(hal, 'bayu', `action-stock.action_production_lot_form/${nomor.g_seri_lacak}`);
      await hal.getByRole('button', { name: /Penelusuran/ }).first().click();
      await foto(hal, 'lacak-nomor-seri');
    },
    'GDG-L3-03': async () => {
      await buka(hal, 'bayu', `action-stock.action_picking_tree_all/${nomor.g_terima_lebih}`);
      await klik(hal, 'Validasi');
      await foto(hal, 'datang-berlebih');
    },
    'GDG-L3-04': async () => {
      await buka(hal, 'bayu', `action-stock.action_picking_tree_all/${nomor.g_salah_kirim}`);
      await foto(hal, 'salah-kirim', [[kancing(hal, 'Retur'), 'bawah']]);
    },
    'GDG-L4-02': async () => {
      await buka(hal, 'wulan', `action-stock.action_picking_tree_all/${nomor.g_terima_impor}`);
      await hal.getByRole('button', { name: /Biaya Impor/ }).first().click();
      await foto(hal, 'biaya-impor');
    },
    'QCK-L3-03': async () => {
      await buka(hal, 'agus', `action-clickerp_customer_calibration.action_result/${nomor.g_hasil_kal}`);
      await foto(hal, 'hasil-kalibrasi', [[kancing(hal, 'Ajukan'), 'kanan']]);
    },
    'QCK-L4-02': async () => {
      await buka(hal, 'dimas', `clickerp.customer.unit/${nomor.g_unit_1}`);
      await foto(hal, 'kalibrasi-ulang-pelanggan', [[kancing(hal, 'Buat Penawaran Kalibrasi'), 'bawah']]);
    },
    'PRD-L2-01': async () => {
      await buka(hal, 'agus', 'action-clickerp_mrp_shopfloor.action_clickerp_shopfloor');
      const pilihan = hal.getByText('Aktifkan Work Center');
      if (await pilihan.count()) { await hal.getByLabel('Meja Rakit').or(hal.locator('input[type=checkbox]')).first().check(); await klik(hal, 'Konfirmasi'); }
      await hal.getByText('Rakit SK-300').first().click(); await beres(hal);
      await foto(hal, 'shop-floor-nomor-komponen');
    },
  });
});
