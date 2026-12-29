// Gambar Pusat Panduan untuk SDM, absensi, dan penggajian. Datanya dari alat/data/74_panduan_sdm.py.
import { alur } from './pustaka.mjs';
import { beres, buka, foto, kancing, klik, nomor, semua } from './bantu-panduan.mjs';

await alur(async (hal) => {
  // Satu layar tanpa langkah tambahan: [orang, alamat, nama gambar, tombol yang ditandai].
  const layar = (orang, alamat, nama, ...tanda) => async () => {
    await buka(hal, orang, alamat);
    await foto(hal, nama, tanda.map((t) => [kancing(hal, t), 'bawah']));
  };
  await semua(hal, {
    'HRG-L1-04': layar('nina', `hcm.onboarding/${nomor.g_masuk_kerja}`, 'masuk-kerja'),
    'HRG-L1-05': async () => {
      await buka(hal, 'dimas', 'kepegawaian-saya');
      await klik(hal, 'Koreksi Absen');
      await foto(hal, 'koreksi-absen');
    },
    'HRG-L1-06': layar('dimas', 'kepegawaian-saya', 'kepegawaian-saya'),
    'HRG-L1-07': layar('nina', 'action-clickerp_hcm_payroll.action_deposit', 'rekap-setoran'),
    'HRG-L2-01': async () => {
      await buka(hal, 'nina', 'payslips').catch(() => {});
      await buka(hal, 'nina', 'action-clickerp_payroll.action_dashboard');
      await hal.locator('.o_menu_sections').getByText('Slip Gaji', { exact: true }).first().click();
      await hal.locator('.o-dropdown--menu').getByText('Siapkan THR', { exact: true }).first().click();
      await hal.locator('.modal input').first().fill('10/03/2027'); await hal.keyboard.press('Tab');
      await foto(hal, 'siapkan-thr');
    },
    'HRG-L2-02': layar('ratna', `hr.overtime.request/${nomor.g_lembur}`, 'lembur-disetujui', 'Setujui'),
    'HRG-L2-03': layar('ratna', `hcm.cash.advance/${nomor.g_kasbon}`, 'kasbon', 'Setujui'),
    'HRG-L2-07': async () => {
      await buka(hal, 'nina', `hr.payslip.run/${nomor.g_run_lalu}`);
      await foto(hal, 'kirim-slip', [[kancing(hal, 'Kirim Slip lewat Email'), 'bawah']]);
    },
    'HRG-L2-08': layar('nina', `hcm.attendance.import/${nomor.g_impor_absen_2}`, 'impor-mesin-absen', 'Periksa Ulang', 'Masukkan ke Absensi'),
    'HRG-L2-09': layar('nina', `hcm.bank.change/${nomor.g_rekening}`, 'ganti-rekening'),
    'HRG-L2-10': layar('nina', 'action-clickerp_hcm.action_document', 'dokumen-segera-habis'),
    'HRG-L2-11': async () => {
      await buka(hal, 'ratna', `hr.appraisal/${nomor.g_penilaian}`);
      if (await kancing(hal, 'Konfirmasi').isVisible()) await klik(hal, 'Konfirmasi');
      await hal.getByRole('tab', { name: 'Nilai Berbobot' }).first().click();
      await hal.locator('.tab-pane.active .o_field_x2many, .o_notebook .o_field_x2many:visible').first().evaluate((b) => b.scrollIntoView({ block: 'center' }));
      await foto(hal, 'nilai-berbobot');
    },
    'HRG-L2-12': layar('nina', 'action-clickerp_hcm_growth.action_skill', 'peta-keahlian'),
    'HRG-L2-14': layar('nina', `hr.employee/${nomor.g_kar_kontrak}`, 'kontrak-hampir-habis'),
    'HRG-L2-15': layar('nina', `hr.leave/${nomor.g_cuti_panjang}`, 'cuti-melahirkan'),
    'HRG-L2-18': async () => {
      await buka(hal, 'ratna', 'action-hr_attendance.action_hr_attendance_settings');
      await hal.locator('.app_settings_block:visible').getByText(/kios/i).first().scrollIntoViewIfNeeded();
      await hal.mouse.move(900, 500); await hal.mouse.wheel(0, 350);
      await foto(hal, 'pengaturan-kios');
    },
    'HRG-L3-01': layar('nina', 'action-clickerp_payroll.action_dashboard', 'dasbor-gaji'),
    'HRG-L3-02': async () => {
      await buka(hal, 'nina', `hr.employee/${nomor.g_kar_kontrak}`);
      await klik(hal, 'Proses Keluar');
      await foto(hal, 'proses-keluar');
    },
    'HRG-L3-03': layar('nina', `hcm.severance/${nomor.g_hak_akhir}`, 'hak-akhir', 'Ajukan'),
    'HRG-L3-04': async () => {
      await buka(hal, 'nina', `hcm.offboarding/${nomor.g_keluar_sales}`);
      const daftar = hal.getByText('Pekerjaan yang Ditinggalkan').first();       // tahapnya tersimpan, jadi bisa sudah maju dari pemotretan sebelumnya
      for (let i = 0; i < 3 && await kancing(hal, 'Kembali').isVisible(); i++) await klik(hal, 'Kembali');
      await klik(hal, 'Lanjut');
      await daftar.waitFor({ state: 'visible' });
      await daftar.evaluate((b) => { b.style.scrollMarginTop = '150px'; b.scrollIntoView({ block: 'start' }); });
      await foto(hal, 'serah-terima-keluar');
    },
    'HRG-L3-05': async () => {
      await buka(hal, 'nina', `hr.payslip.run/${nomor.g_run}`);
      await hal.getByRole('button', { name: /Menghalangi/ }).first().click(); await beres(hal);
      await foto(hal, 'gaji-tertahan');
    },
    'HRG-L3-06': layar('nina', `hcm.commission.period/${nomor.g_komisi}`, 'komisi-bulanan'),
    'HRG-L3-07': layar('nina', `hcm.employee.note/${nomor.g_peringatan}`, 'surat-peringatan'),
    'HRG-L4-01': layar('nina', 'action-clickerp_payroll.action_audit_trail', 'jejak-audit-gaji'),
    'HRG-L4-02': async () => {
      await buka(hal, 'nina', `hcm.policy/${nomor.g_kebijakan}`);
      await klik(hal, 'Panduan Pengaturan');
      await foto(hal, 'panduan-pengaturan-sdm');
    },
    'HRG-L4-04': layar('nina', `hcm.pulse/${nomor.g_survei}`, 'survei-karyawan', 'Buka Survei'),
  });
});
