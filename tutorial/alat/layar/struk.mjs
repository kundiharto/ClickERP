// Bab aplikasi/pengeluaran, bagian "foto struk": Ratna mengunggah foto struk fiktif, membacanya, lalu mencocokkan hasilnya.
// Jawaban AI-nya tiruan dan tetap (lihat data/72_struk_ai.py), supaya gambar tidak bergantung pada kunci AI. Mulai dari "awal".
import { createServer } from 'node:http';
import { alur, pastikan, potret, tombol } from './pustaka.mjs';
import { sebagai, tenang } from './bantu-app.mjs';

const kemarin = new Date(Date.now() - 864e5);
const iso = kemarin.toLocaleDateString('sv-SE', { timeZone: 'Asia/Jakarta' });
const isi = { merchant: 'SPBU Contoh Cihampelas', date: iso, total: 185000, currency: 'IDR', summary: 'Bensin Pertalite', category: 'Travel & akomodasi' };
const terima = [];
const tiruan = createServer((minta, jawab) => {
  let badan = '';
  minta.on('data', (d) => { badan += d; });
  minta.on('end', () => {
    const blok = JSON.parse(badan).messages[0].content[0];
    terima.push(`${blok.type} ${blok.source?.media_type ?? ''}`);
    jawab.setHeader('content-type', 'application/json');
    jawab.end(JSON.stringify({ content: [{ type: 'tool_use', id: 't1', name: 'extract_receipt', input: isi }], stop_reason: 'tool_use' }));
  });
}).listen(8099, '127.0.0.1');

const STRUK = `<body style="margin:0;background:#8a8278"><div style="width:420px;margin:50px auto;padding:34px;background:#fdfcf7;font:20px/1.55 Menlo,monospace;transform:rotate(-1.2deg)">
<center><b>SPBU CONTOH CIHAMPELAS</b><br>Jl. Contoh No. 1, Bandung<br>(struk fiktif untuk latihan)</center><hr>
Tanggal : ${iso.split('-').reverse().join('/')}<br>Pompa&nbsp;&nbsp; : 03<br>Produk&nbsp; : PERTALITE<br>Volume&nbsp; : 18,50 L<br>Harga/L : Rp 10.000<hr><b>TOTAL&nbsp;&nbsp; : Rp 185.000</b><br>Tunai&nbsp;&nbsp; : Rp 200.000<br>Kembali : Rp 15.000<hr><center>Terima kasih</center></div></body>`;

await alur(async (hal) => {
  const kertas = await hal.context().newPage();
  await kertas.setViewportSize({ width: 600, height: 760 });
  await kertas.setContent(STRUK);
  const foto = await kertas.screenshot({ type: 'jpeg', quality: 85 });
  await kertas.close();

  await sebagai(hal, 'ratna', 'Pengeluaran');
  await potret(hal, 'pengeluaran/05-unggah', { tanda: [[hal.locator('.o_button_upload_expense').first(), 'bawah']] });
  const pilihBerkas = hal.waitForEvent('filechooser');
  await hal.locator('.o_button_upload_expense').first().click();
  await (await pilihBerkas).setFiles({ name: 'struk-bensin.jpg', mimeType: 'image/jpeg', buffer: foto });
  await hal.locator('.o_data_row [name=nb_attachment]').first().waitFor();
  await tenang(hal);
  await hal.locator('.o_data_row').first().locator('td[name=date]').click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await hal.getByText('Struk sudah ada, isinya belum dibaca').waitFor();
  await tenang(hal);
  await potret(hal, 'pengeluaran/06-baca', { tanda: [[tombol(hal, 'Baca Struk'), 'bawah']] });
  await tombol(hal, 'Baca Struk').click();
  await hal.waitForSelector('[name=clickerp_receipt_check]', { timeout: 30000 });
  await tenang(hal);
  await pastikan(hal, '.o_form_view', ['Cocokkan dengan struk', 'Tanggal, Total, Kategori']);
  console.log('TERKIRIM', terima, '| ISI', (await hal.locator('.o_form_sheet').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 500));
  await potret(hal, 'pengeluaran/07-cocokkan', { tanda: [[hal.locator('[name=clickerp_receipt_check]').first(), 'kanan'], [hal.locator('div[name=total_amount_currency]').first(), 'kanan'], [tombol(hal, 'Ajukan'), 'bawah']] });
}).finally(() => tiruan.close());
