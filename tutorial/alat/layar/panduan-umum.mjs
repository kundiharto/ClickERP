// Gambar Pusat Panduan untuk IT, Manajemen, dan lintas peran. Datanya dari alat/data/75_kinerja.py dan 76_panduan_umum.py.
import { alur } from './pustaka.mjs';
import { beres, buka, foto, kancing, klik, nomor, semua } from './bantu-panduan.mjs';

await alur(async (hal) => {
  const layar = (orang, alamat, nama, ...tanda) => async () => {
    await buka(hal, orang, alamat);
    await foto(hal, nama, tanda.map((t) => [kancing(hal, t), 'bawah']));
  };
  const barisPertama = async () => { await hal.locator('.o_data_row, .o_kanban_record:not(.o_kanban_ghost)').first().click(); await beres(hal); };
  await semua(hal, {
    'ITM-L1-02': layar('ratna', `users/${nomor.g_akun_baru}`, 'akun-baru-peran'),
    'ITM-L2-03': layar('ratna', `users/${nomor.g_akun_impor}`, 'akun-tanpa-peran'),
    'ITM-L2-04': layar('ratna', 'action-clickerp_mcp.action_mcp_settings', 'sambungan-ai'),
    'ITM-L2-05': layar('ratna', 'action-clickerp_documents.action_central', 'sentralisasi-berkas'),
    'ITM-L2-06': async () => {
      await buka(hal, 'ratna', `contacts/${nomor.g_klinik_baru}`);
      await foto(hal, 'berhenti-promosi', [[hal.getByText('Catat Permintaan Berhenti').first(), 'kanan']]);
    },
    'ITM-L2-09': async () => {
      await buka(hal, 'ratna', 'contacts');
      await hal.locator('.o_control_panel .o_cp_action_menus .dropdown-toggle, .o_control_panel .o_cp_action_menus button').first().click(); await beres(hal);
      await hal.locator('.o-dropdown--menu').getByText('Impor', { exact: false }).first().click();
      await foto(hal, 'impor-kontak');
    },
    'ITM-L3-01': layar('ratna', 'action-clickerp_product_dedupe.action_product_pairs', 'produk-ganda'),
    'ITM-L3-02': layar('ratna', 'action-clickerp_pi_content.action_pi_product_website', 'halaman-produk-rusak'),
    'ITM-L3-03': layar('ratna', 'users', 'cabut-akses'),
    'ITM-L3-04': layar('ratna', 'action-clickerp_partner_dedupe.action_candidates', 'kontak-ganda'),
    'ITM-L3-05': async () => {
      await buka(hal, 'ratna', `users/${nomor.g_akun_baru}`);
      await hal.getByRole('tab', { name: 'Keamanan' }).first().click();
      await foto(hal, 'keamanan-akun');
    },
    'ITM-L4-01': async () => {
      await buka(hal, 'ratna', 'action-clickerp_marketing_automation.action_campaign');
      await hal.locator('.o_control_panel').getByRole('button', { name: 'Baru', exact: true }).first().click(); await beres(hal);
      await hal.locator('.o_form_view [name=name] input, .o_form_view [name=name] textarea').first().fill('Promo awal tahun');
      await klik(hal, 'Muat Templat');
      await foto(hal, 'kampanye-templat');
    },
    'ITM-L4-02': layar('ratna', 'action-clickerp_ai.action_ai_log', 'log-audit-ai'),
    'ITM-L4-03': layar('ratna', 'visitors', 'pengunjung-situs'),
    'ITM-L4-04': layar('ratna', 'pencadangan', 'pencadangan'),
    'MGT-L2-01': layar('ratna', `clickerp.approval.delegation/${nomor.g_pengganti}`, 'pengganti-penyetuju'),
    'MGT-L4-01': async () => {
      await buka(hal, 'ratna', 'sales');
      await hal.locator('.o_menu_sections').getByText('Konfigurasi', { exact: true }).first().click();
      await hal.locator('.o-dropdown--menu').getByText('Kendali Penjualan', { exact: true }).first().click();
      await foto(hal, 'kendali-penjualan');
    },
    'MGT-L4-02': layar('dimas', `sales/${nomor.g_penunggak}`, 'pelanggan-menunggak'),
    'MGT-L4-03': layar('ratna', `clickerp.sales.target/${nomor.g_target}`, 'target-penjualan'),
    'MGT-L4-04': layar('ratna', 'action-clickerp_approvals.action_gate', 'gerbang-persetujuan'),
    'MGT-L4-05': layar('ratna', 'action-clickerp_performance.action_page_radar', 'peta-hambatan'),
    'MGT-L4-06': async () => {
      await buka(hal, 'ratna', 'action-clickerp_performance.action_period');
      await barisPertama();
      await foto(hal, 'kunci-periode-kinerja');
    },
    'MGT-L4-07': layar('ratna', 'action-clickerp_insights.action_insight_rule', 'aturan-peringatan'),
    'MGT-L4-08': layar('ratna', `hcm.commission.plan/${nomor.g_skema}`, 'skema-komisi'),
    'MGT-L4-09': layar('ratna', 'action-clickerp_sales_marketing_report.action_page_team', 'laporan-tim'),
    'E2E-L3-01': async () => {
      await buka(hal, 'dimas', `sales/${nomor.g_indent}`);
      await hal.locator('.o_field_x2many .o_data_row').first().evaluate((b) => b.scrollIntoView({ block: 'center' }));
      await foto(hal, 'siap-dan-indent');
    },
    'E2E-L3-03': layar('wulan', `purchase-orders/${nomor.g_mundur_po}`, 'po-mundur'),
  });
});
