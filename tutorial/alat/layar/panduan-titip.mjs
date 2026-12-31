// Gambar Pusat Panduan untuk pembagian komisi, titip jual, profil kontak, jaminan tender, dan klaim garansi. Datanya dari alat/data/82_panduan_titip.py.
import { alur } from './pustaka.mjs';
import { beres, buka, foto, kancing, klik, nomor, semua } from './bantu-panduan.mjs';

const tengah = (loc, block = 'center') => loc.evaluate((b, block) => b.scrollIntoView({ block }), block);
const isian = (hal, nama) => hal.locator(`.o_field_widget[name=${nama}]`).first();

await alur(async (hal) => {
  await semua(hal, {
    'MGT-L4-13': async () => {
      await buka(hal, 'ratna', `action-clickerp_sales_attribution.action_attribution/${nomor.g_kontribusi}`);
      const bukti = hal.getByRole('tab', { name: 'Siapa Mengerjakan Apa', exact: true });
      await foto(hal, 'komisi-pembagian', [[kancing(hal, 'Setujui'), 'bawah'], [kancing(hal, 'Tolak'), 'bawah'], [hal.locator('th[data-name=percent]'), 'atas']]);
      await bukti.click();
      await beres(hal);
      await foto(hal, 'komisi-bukti', [[bukti, 'atas'], [hal.locator('th[data-name=evidence]'), 'atas']]);
    },
    'SLB-L2-07': async () => {
      await buka(hal, 'dimas', `action-clickerp_consignment.action_point/${nomor.g_titip}`);
      await foto(hal, 'titip-toko', [[kancing(hal, 'Kirim Barang'), 'bawah'], [kancing(hal, 'Catat yang Laku'), 'bawah'], [kancing(hal, 'Tarik Kembali'), 'kanan']]);
      await klik(hal, 'Catat yang Laku');
      const baris = hal.locator('.o_field_widget[name=line_ids] .o_data_row');
      for (const [n, sisa] of [[0, '13'], [1, '4']]) {
        await baris.nth(n).locator('td[name=counted]').click();
        await baris.nth(n).locator('[name=counted] input').fill(sisa);
        await hal.keyboard.press('Tab');
        await beres(hal);
      }
      await foto(hal, 'titip-laku', [[kancing(hal, 'Buat Pesanan'), 'bawah'], [hal.locator('th[data-name=counted]'), 'atas'], [hal.locator('th[data-name=qty]'), 'atas']]);
    },
    'SLB-L2-08': async () => {
      await buka(hal, 'dimas', `contacts/${nomor.g_profil}`);
      await tengah(isian(hal, 'child_ids'), 'end');
      await foto(hal, 'kontak-peran', [[hal.locator('.o_field_widget[name=child_ids] .o_kanban_record', { hasText: 'Hendra' }).first(), 'atas'], [hal.locator('.o_field_widget[name=child_ids] .o_kanban_record', { hasText: 'Sari' }).first(), 'atas']]);
      const tab = hal.getByRole('tab', { name: 'Profil', exact: true });
      await tab.click();
      await beres(hal);
      await tengah(isian(hal, 'relation_ids'));
      await foto(hal, 'kontak-hubungan', [[tab, 'atas'], [isian(hal, 'relation_ids'), 'kiri']]);
      await buka(hal, 'dimas', `sales/${nomor.g_tawar_peran}`);
      await hal.locator('button[name=action_quotation_send]:visible').first().click();
      await hal.waitForSelector('.modal .o_form_view', { timeout: 60000 });
      await foto(hal, 'tawar-penerima', [[hal.locator('.modal .o_field_widget[name=partner_ids]').first(), 'atas']]);
    },
    'SLP-L2-04': async () => {
      await buka(hal, 'dimas', `action-crm.crm_lead_action_pipeline/${nomor.g_peluang_pabrik}`);
      await hal.locator('.o_cp_action_menus button').first().click();
      await foto(hal, 'jaminan-peluang', [[hal.getByRole('menuitem', { name: 'Catat Jaminan Tender' }).first(), 'kiri']]);
      await buka(hal, 'dimas', `action-clickerp_tender_bond.action_bond/${nomor.g_jaminan_draf}`);
      await tengah(isian(hal, 'amount'));
      await foto(hal, 'jaminan-draf', [[kancing(hal, 'Nyatakan Berlaku'), 'bawah'], [isian(hal, 'percent'), 'atas'], [isian(hal, 'deposit'), 'atas']]);
      await buka(hal, 'dimas', `action-clickerp_tender_bond.action_bond/${nomor.g_jaminan_tarik}`);
      await foto(hal, 'jaminan-tarik', [[kancing(hal, 'Sudah Dikembalikan'), 'bawah'], [kancing(hal, 'Perpanjang'), 'bawah']]);
      await buka(hal, 'maya', 'action-clickerp_tender_bond.action_bond_money');
      await foto(hal, 'jaminan-uang', [[hal.locator('th[data-name=held]'), 'atas']]);
    },
    'PUR-L2-06': async () => {
      await buka(hal, 'bayu', `action-clickerp_consignment.action_vendor/${nomor.g_vendor_titip}`);
      await foto(hal, 'pemasok-penitip', [[kancing(hal, 'Tagihkan yang Laku'), 'bawah'], [kancing(hal, 'Terima Barang'), 'bawah'], [isian(hal, 'line_ids'), 'atas']]);
      await buka(hal, 'bayu', 'action-clickerp_consignment.action_sold');
      await hal.locator('.o_group_header').first().click();
      await foto(hal, 'pemasok-laku', [[hal.locator('th[data-name=open_qty]'), 'atas'], [hal.locator('th[data-name=price]'), 'atas']]);
    },
    'ADS-L2-05': async () => {
      await buka(hal, 'fajar', `action-clickerp_helpdesk.action_ticket/${nomor.g_klaim_3}`);
      await tengah(isian(hal, 'history_note'));
      await foto(hal, 'klaim-berulang', [[kancing(hal, 'Minta Perbaikan'), 'atas'], [kancing(hal, 'Catat Ongkos Garansi'), 'bawah'], [isian(hal, 'history_note'), 'atas'], [kancing(hal, 'Lihat Riwayat'), 'kanan'], [isian(hal, 'warranty_state'), 'kanan']]);
      await buka(hal, 'fajar', 'action-clickerp_warranty.action_claims');
      await foto(hal, 'klaim-riwayat', [[hal.locator('th[data-name=serial]'), 'atas'], [hal.locator('th[data-name=claim_result]'), 'atas']]);
      await buka(hal, 'fajar', `action-clickerp_helpdesk.action_ticket/${nomor.g_klaim_3}`);
      await klik(hal, 'Catat Ongkos Garansi');
      await hal.locator('.modal .o_field_widget[name=note] input').fill('Ongkos kirim ke pabrik');
      await hal.locator('.modal .o_field_widget[name=amount] input').fill('75000');
      await foto(hal, 'klaim-ongkos', [[hal.locator('.modal .o_field_widget[name=note]'), 'atas'], [hal.locator('.modal .o_field_widget[name=amount]'), 'atas']]);
    },
  });
});
