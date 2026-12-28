// Gambar Pusat Panduan untuk Sales, Sales Proyek, dan Admin Sales. Datanya dari alat/data/70_panduan_jual.py.
import { alur } from './pustaka.mjs';
import { beres, buka, foto, kancing, klik, nomor, semua } from './bantu-panduan.mjs';

await alur(async (hal) => {
  const isi = (nama, wadah = '.modal') => hal.locator(`${wadah} [name=${nama}] input, ${wadah} [name=${nama}] textarea`).first();
  await semua(hal, {
    'SLB-L2-02': async () => {
      await buka(hal, 'dimas', `sales/${nomor.g_termin}`);
      await foto(hal, 'termin-perlu-persetujuan', [[kancing(hal, 'Ajukan Persetujuan'), 'atas']]);
    },
    'SLB-L2-03': async () => {
      await buka(hal, 'dimas', `sales/${nomor.g_moq}`);
      await foto(hal, 'moq-perlu-persetujuan', [[kancing(hal, 'Ajukan Persetujuan'), 'atas']]);
    },
    'ADS-L3-01': async () => {
      await buka(hal, 'dimas', `sales/${nomor.g_po_dobel}`);
      await foto(hal, 'po-sudah-dipakai');
    },
    'SLP-L3-02': async () => {
      await buka(hal, 'dimas', `sales/${nomor.g_sewa_2}`);
      await klik(hal, 'Tambah Sewa');
      await isi('equipment_id').fill('Dehumidifier');
      await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: 'Dehumidifier' }).first().click();
      await beres(hal);
      const hari = (n) => { const d = new Date(Date.now() + n * 864e5); return d.toLocaleDateString('id-ID', { day: '2-digit', month: '2-digit', year: 'numeric', timeZone: 'Asia/Jakarta' }); };
      await isi('date_out').fill(hari(8)); await hal.keyboard.press('Tab'); await beres(hal);
      await isi('date_back').fill(hari(11)); await hal.keyboard.press('Tab'); await beres(hal);
      await foto(hal, 'sewa-bentrok', [[kancing(hal, 'Pakai Tanggal Itu'), 'kanan']]);
      await buka(hal, 'dimas', 'kalender-sewa');
      await hal.locator('.o_calendar_button_next').first().click();
      await foto(hal, 'sewa-kalender');
    },
    'SLB-L4-02': async () => {
      await buka(hal, 'ratna', `pricelists/${nomor.g_harga_baru}`);
      await foto(hal, 'daftar-harga-baru');
    },
    'SLB-L1-04': async () => {
      await buka(hal, 'ratna', `sales/${nomor.g_konfirmasi}`);
      await foto(hal, 'konfirmasi-order-diminta', [[kancing(hal, 'Kirim Konfirmasi Order'), 'atas']]);
      await klik(hal, 'Kirim Konfirmasi Order');
      await foto(hal, 'konfirmasi-order-kirim');
    },
    'SLB-L3-02': async () => {
      await buka(hal, 'dimas', `sales/${nomor.g_mundur}`);
      await foto(hal, 'ubah-pesanan', [[kancing(hal, 'Ajukan Diskon'), 'atas'], [kancing(hal, 'Ajukan Termin'), 'bawah']]);
    },
    'SLB-L3-04': async () => {
      await buka(hal, 'ratna', 'action-clickerp_wa_hub.action_wa_delegation');
      await hal.locator('.o_data_row, .o_kanban_record').first().click();
      await foto(hal, 'delegasi-whatsapp', [[kancing(hal, 'Akhiri Sekarang'), 'kanan']]);
    },
    'SLP-L2-01': async () => {
      await buka(hal, 'dimas', 'action-clickerp_pi_capability.action_capability_search');
      const form = '.o_form_view';
      await isi('parameter_id', form).fill('Suhu');
      await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: /^Suhu$|Suhu/ }).last().click(); await beres(hal);
      await isi('range_min', form).fill('0'); await isi('range_max', form).fill('300');
      await isi('unit_id', form).fill('Celsius');
      await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: '°C' }).first().click(); await beres(hal);
      await klik(hal, 'Cari');
      await foto(hal, 'cari-kemampuan');
    },
    'SLP-L4-01': async () => {
      await buka(hal, 'dimas', 'action-crm.crm_lead_action_forecast');
      await klik(hal, 'Isi dari Penawaran');
      await foto(hal, 'prakiraan-isi-dari-penawaran', [[kancing(hal, 'Isi Peluang'), 'kanan']]);
    },
    'ADS-L1-04': async () => {
      await buka(hal, 'dimas', `sales/${nomor.g_po_cocok}`);
      await klik(hal, 'Cocokkan PO');
      await isi('po_text', 'body').fill('No PO: PO/KSB/2026/131\nAC Split 1 PK\t5\t4000000\t20000000\nJasa Pemasangan AC\t5\t250000\t1250000');
      await klik(hal, 'Baca PO');
      await foto(hal, 'cocokkan-po');
    },
    'ADS-L2-04': async () => {
      await buka(hal, 'fajar', 'action-clickerp_helpdesk.action_ticket_rating');
      await foto(hal, 'penilaian-pelanggan');
    },
    'ADS-L3-02': async () => {
      await buka(hal, 'fajar', 'action-clickerp_helpdesk.action_ticket_mine');
      await hal.getByText('Pembersih udara mati sendiri').first().click();
      await foto(hal, 'garansi-tiket', [[kancing(hal, 'Minta Perbaikan'), 'atas']]);
    },
    'ADS-L4-01': async () => {
      await buka(hal, 'ratna', 'action-clickerp_helpdesk.action_ticket_sla');
      await foto(hal, 'analisis-sla');
    },
    'SLB-L4-01': async () => {
      await buka(hal, 'dimas', 'action-clickerp_sales_marketing_report.action_page_user');
      await foto(hal, 'scorecard-sales');
    },
    'SLB-L3-03': async () => {
      await buka(hal, 'dimas', 'action-clickerp_insights.action_page_inbox');
      await hal.getByText(/S00021/).first().click();
      await foto(hal, 'impor-mundur');
    },
    'SLB-L1-03': async () => {
      await buka(hal, 'dimas', 'action-clickerp_insights.action_page_inbox');
      await foto(hal, 'rekomendasi-penjualan');
    },
  });
});
