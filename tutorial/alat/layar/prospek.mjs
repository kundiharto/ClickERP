// Studi kasus 1: Dimas mencatat permintaan klinik sebagai Inquiry. Mulai dari titik simpan "awal".
import { alur, baru, ciutkanSidebar, masuk, menuKiri, muatUlang, pastikan, potret, tenang, tombol } from './pustaka.mjs';

const PESAN = `Selamat pagi, saya Laras Anggraini dari PT Klinik Sehat Bersama.
Email: laras@kliniksehat.example.com
Kami butuh:
4 unit AC Split 1 PK
10 unit Pembersih Udara SK-200
Mohon penawarannya. Terima kasih.`;

await alur(async (hal) => {
  await masuk(hal, 'dimas');
  await ciutkanSidebar(hal);
  await menuKiri(hal, 'Produk Intelijen');
  await baru(hal);
  const cepat = hal.locator('.o_form_view');
  await cepat.locator('textarea').first().fill(PESAN);
  await cepat.locator('textarea').first().evaluate((el) => { el.scrollTop = 0; });
  const baca = cepat.locator('button').filter({ hasText: 'Baca Teks' }).first();
  await potret(hal, 'prospek/01-tempel', { tanda: [[cepat.locator('textarea').first()], [baca, 'bawah']] });
  await baca.click();
  await cepat.getByText('Hasil bacaan').waitFor();
  await tenang(hal);
  await pastikan(hal, '.o_form_view', ['laras@kliniksehat.example.com', 'PT Klinik Sehat Bersama', 'Perlu dicek']);
  await cepat.getByText('Hasil bacaan').evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await potret(hal, 'prospek/02-hasil-bacaan', { tanda: [[cepat.getByText('Perlu dicek').first(), 'kanan'], [cepat.getByRole('button', { name: 'Terapkan', exact: true }), 'bawah']] });
  await cepat.getByRole('button', { name: 'Terapkan', exact: true }).click(); // sekaligus menyimpan
  await tenang(hal);
  await muatUlang(hal);
  await pastikan(hal, '.o_form_view', ['INQ-0001', 'Permintaan produk — PT Klinik Sehat Bersama']);
  await potret(hal, 'prospek/03-inquiry', { tanda: [[tombol(hal, 'Cocokkan Produk')], [hal.locator('div[name=lead_id]').first(), 'kanan'], [hal.locator('div[name=partner_id]').first(), 'kanan']] });
  await tombol(hal, 'Cocokkan Produk').click();
  await tenang(hal);
  await muatUlang(hal);
  for (const [n, produk] of ['AC Split', 'Pembersih Udara'].entries()) {
    await hal.locator('.o_form_view .o_data_row').filter({ hasText: produk }).locator('td').nth(1).click();
    const jendela = hal.locator('.modal');
    await jendela.waitFor();
    await tenang(hal);
    const pilih = jendela.getByRole('button', { name: 'Pilih', exact: true }).first();
    if (!n) await potret(hal, 'prospek/04-kecocokan', { tanda: [[pilih, 'bawah']] });
    await pilih.click();
    await tenang(hal);
    if (!n) {
      await pastikan(hal, '.modal', ['Belum Ada Penawaran', 'Buat versi penawaran lalu ajukan persetujuan harga.']);
  await hal.getByText('Menghitung harga').first().waitFor({ state: 'hidden' });
      await potret(hal, 'prospek/05-harga', { tanda: [[jendela.locator('[name=next_action], [name=next_step]').first(), 'kanan']] });
    }
    await jendela.getByRole('button', { name: 'Simpan', exact: true }).first().click();
    await tenang(hal);
  }
  // Lead dibuat otomatis, tetapi baru tampil di Pipeline setelah menjadi peluang.
  await muatUlang(hal);
  await hal.locator('div[name=lead_id] a').first().click();
  await tenang(hal);
  const ubah = tombol(hal, 'Konversi Menjadi Peluang');
  await potret(hal, 'prospek/06-lead', { tanda: [[ubah, 'bawah']] });
  await ubah.click();
  await tombol(hal, 'Penawaran Baru').waitFor();
  await menuKiri(hal, 'CRM');
  const kartu = hal.locator('.o_kanban_record:not(.o_kanban_ghost)').filter({ hasText: 'Permintaan produk' }).first();
  await kartu.waitFor();
  await potret(hal, 'prospek/07-pipeline', { tanda: [[kartu, 'kanan']] });
});
