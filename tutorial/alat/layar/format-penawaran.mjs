// Bab "Penawaran dan pesanan", bagian surat penawaran: Ratna mengatur format surat, Dimas mengisi profil dan templatnya. Mulai dari "awal".
import { execFileSync } from 'node:child_process';
import { mkdir, writeFile } from 'node:fs/promises';
import sharp from 'sharp';
import { ALAMAT, KELUARAN, alur, pastikan, pilih, simpanForm, tenang } from './pustaka.mjs';
import { foto, isiKolom, kancing, menuLagi, sebagai, sepi, tab, tekan } from './bantu-jual.mjs';

const isi = async (hal, apa) => console.log(apa, (await hal.locator('.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1200));

await alur(async (hal) => {
  // 1. Format surat, sama untuk semua sales
  await sebagai(hal, 'ratna', 'Penjualan');
  await menuLagi(hal, 'Konfigurasi', 'Format Penawaran');
  await isiKolom(hal, 'tagline', 'Udara bersih, ruang kerja nyaman');
  await tekan(hal, 'Tambahkan baris');
  await hal.locator('.o_selected_row [name=name] input').fill('Pengiriman');
  await hal.locator('.o_selected_row [name=text] textarea').fill('7 hari setelah pesanan disetujui');
  await hal.locator('.o_form_view .oe_title').first().click(); // menutup baris; bila tidak, ketikan berikutnya masuk ke baris ini
  await tenang(hal);
  await isiKolom(hal, 'bank_heading', 'PT Sejuk Karya Nusantara');
  await isiKolom(hal, 'bank_lines', 'Bank Contoh 000-111-2222');
  await isiKolom(hal, 'general_conditions', 'Harga berlaku 14 hari sejak tanggal penawaran.\nBiaya pemasangan belum termasuk pipa tambahan.');
  await simpanForm(hal);
  await isi(hal, 'FORMAT');
  await hal.setViewportSize({ width: 1280, height: 1080 }); // slogan dan baris Catatan berjauhan; layar biasa tidak memuat keduanya
  await tenang(hal);
  await foto(hal, 'format-penawaran/01-format', { tanda: [[hal.locator('[name=tagline]').first(), 'kiri'], [hal.locator('.o_field_x2many .o_data_row').first(), 'kiri'], [kancing(hal, 'Lihat Contoh PDF'), 'kanan']] });
  await hal.setViewportSize({ width: 1280, height: 800 });

  // 2. Profil dan templat milik Dimas
  await sebagai(hal, 'dimas', 'Penjualan');
  await menuLagi(hal, 'Order', 'Profil Sales Saya');
  await isiKolom(hal, 'phone', '+62 812 0000 0101');
  await simpanForm(hal);
  await isi(hal, 'PROFIL');
  await foto(hal, 'format-penawaran/02-profil', { tanda: [[hal.locator('div[name=phone]').first(), 'atas'], [hal.locator('.o_form_view .nav-tabs').getByText('Templat Email').first(), 'atas'], [hal.locator('.o_form_view .nav-tabs').getByText('Templat WhatsApp').first(), 'atas']] });
  await tekan(hal, 'Tambahkan baris');
  await hal.locator('.modal, .o_form_view').last().waitFor();
  await tenang(hal);
  console.log('TEMPLAT', (await hal.locator('.modal').innerText().catch(() => 'tanpa jendela')).replace(/\s*\n+\s*/g, ' | ').slice(0, 1500));
  await foto(hal, 'format-penawaran/03-templat');

  // 3. Surat yang diterima pelanggan
  const panggil = (method, args) => hal.evaluate(async ([method, args]) => (await (await fetch(`/web/dataset/call_kw/sale.order/${method}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params: { model: 'sale.order', method, args, kwargs: {} } }) })).json()).result, [method, args]);
  const [pesanan] = await panggil('search', [[['name', '=', 'S00002']]]);
  const [id] = [await panggil('copy', [[pesanan]])].flat(); // salinannya masih penawaran, jadi judul suratnya "Penawaran Harga"
  const pdf = await hal.context().request.get(`${ALAMAT}/report/pdf/sale.report_saleorder/${id}`, { timeout: 90000 });
  const dir = process.env.KERJA ?? '/tmp';
  await writeFile(`${dir}/surat.pdf`, await pdf.body());
  execFileSync('qlmanage', ['-t', '-s', '1600', '-o', dir, `${dir}/surat.pdf`], { stdio: 'ignore' }); // pembaca PDF bawaan macOS
  await mkdir(`${KELUARAN}/format-penawaran`, { recursive: true });
  for (const a of ['', '.gelap']) await sharp(`${dir}/surat.pdf.png`).webp({ quality: 82 }).toFile(`${KELUARAN}/format-penawaran/04-surat${a}.webp`);
});
