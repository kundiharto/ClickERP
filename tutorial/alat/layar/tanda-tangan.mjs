// Bab "Tanda tangan elektronik": templat berita acara, permintaan untuk dua pihak, lalu penandatanganan lewat tautan. Mulai dari "awal".
import { ALAMAT, alur, pilih, potret, simpanForm, tenang } from './pustaka.mjs';
import { foto, isiKolom, kancing, sebagai, tab, tekan, sepi } from './bantu-jual.mjs';
import { pdfContoh } from './bantu-pdf.mjs';

await alur(async (hal) => {
  const f = hal.locator('.o_form_view'), jendela = hal.locator('.modal').first();
  const berkas = await pdfContoh('Berita Acara Serah Terima.pdf', '<h1>Berita Acara Serah Terima</h1><p>Empat unit AC Split 1 PK telah dipasang di PT Klinik Sehat Bersama, diuji selama 15 menit, dan bekerja dengan baik.</p><p>Contoh dokumen untuk latihan ClickERP.</p><p style="margin-top:360px">PT Sejuk Karya Nusantara<span style="margin-left:180px">PT Klinik Sehat Bersama</span></p>');
  const baris = async (isian) => {
    await f.getByText('Tambahkan baris').first().click();
    await tenang(hal);
    for (const [kolom, nilai, jenis] of isian) {
      const i = hal.locator(`.o_selected_row [name=${kolom}] input, .o_selected_row [name=${kolom}] select`).first();
      if (jenis === 'pilih') { await i.fill(nilai); await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: nilai }).first().click(); await tenang(hal); }
      else await i.fill(nilai);
    }
  };
  await sebagai(hal, 'ratna', 'Sign', 'Templat');
  await hal.locator('.o_list_button_add').first().click();
  await hal.waitForSelector('.o_form_view'); await tenang(hal);
  await isiKolom(hal, 'name', 'Berita acara serah terima');
  await f.locator('[name=datas] input[type=file]').setInputFiles(berkas);
  await tenang(hal);
  await baris([['name', 'Tanda tangan perusahaan'], ['role_id', 'Pihak Pertama', 'pilih'], ['pos_x', '10'], ['pos_y', '62']]);
  await baris([['name', 'Tanda tangan pelanggan'], ['role_id', 'Pihak Kedua', 'pilih'], ['pos_x', '52'], ['pos_y', '62']]);
  await simpanForm(hal);
  console.log('TEMPLAT', (await f.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1200));
  await foto(hal, 'tanda-tangan/01-templat', { tanda: [[f.locator('[name=datas]').first(), 'kanan'], [f.locator('[name=item_ids] .o_data_row').first(), 'dalam'], [kancing(hal, 'Minta Tanda Tangan'), 'bawah']] });
  await tekan(hal, 'Minta Tanda Tangan');
  await hal.waitForTimeout(800); await tenang(hal);
  console.log('MINTA', (await hal.locator('.modal, .o_form_view').last().innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1200));
  for (const [n, siapa] of [[0, 'Ratna Wijaya'], [1, 'Laras']]) {
    const b = jendela.locator('.o_field_x2many .o_data_row').nth(n);
    await b.locator('[name=partner_id]').click();
    await b.locator('[name=partner_id] input').fill(siapa);
    await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: siapa }).first().click();
    await tenang(hal);
  }
  await jendela.locator('[name=name]').first().click(); // menutup baris
  await tenang(hal);
  await foto(hal, 'tanda-tangan/02-permintaan', { potong: { x: 152, y: 120, width: 976, height: 640 }, tanda: [[jendela.locator('.o_field_x2many .o_data_row').nth(1), 'dalam'], [jendela.locator('[name=valid_until]').first(), 'dalam'], [kancing(hal, 'Kirim', '.modal'), 'bawah']] });
  await kancing(hal, 'Kirim', '.modal').click();
  await hal.waitForSelector('.modal', { state: 'detached' });
  await sepi(hal); await tenang(hal);
  // Pengganti email: tautan setiap penandatangan dibaca dari datanya
  const tautan = await hal.evaluate(async () => {
    const r = await fetch('/web/dataset/call_kw/clickerp.sign.signer/search_read', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ jsonrpc: '2.0', id: 1, params: { model: 'clickerp.sign.signer', method: 'search_read', args: [[], ['sign_url']], kwargs: { order: 'id desc', limit: 2 } } }) });
    return (await r.json()).result.map((b) => b.sign_url).reverse();
  });
  console.log('TAUTAN', tautan.length);
  const tamu = await hal.context().browser().newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1.5, locale: 'id-ID' });
  for (const [n, t] of tautan.entries()) {
    const h = await tamu.newPage();
    await h.goto(t.replace(/^https?:\/\/[^/]+/, ALAMAT));
    await h.waitForTimeout(2500);
    console.log('HALAMAN', (await h.locator('body').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 700));
    await h.locator('input[data-typed]').first().fill(n ? 'Laras' : 'Ratna Wijaya');
    await h.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await h.waitForTimeout(500);
    if (n) await potret(h, 'tanda-tangan/03-menandatangani', { tanda: [[h.locator('input[data-typed]').first(), 'kanan'], [h.locator('#submit'), 'bawah']] });
    await h.locator('#submit').click();
    await h.waitForTimeout(2500);
    console.log('SELESAI', (await h.locator('body').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 400));
  }
  await tamu.close();
  await hal.reload(); await hal.waitForSelector('.o_form_view'); await tenang(hal);
  console.log('AKHIR', (await f.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 900));
  await foto(hal, 'tanda-tangan/04-selesai', { tanda: [[kancing(hal, 'Unduh Dokumen'), 'bawah'], [kancing(hal, 'Unduh Sertifikat'), 'bawah']] });
  await tab(hal, 'Jejak Audit');
  console.log('AUDIT', (await f.innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1500));
});
