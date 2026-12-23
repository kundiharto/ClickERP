// Fungsi tambahan untuk skrip bab penjualan, Produk Intelijen, dan pemasaran. Dasarnya tetap pustaka.mjs.
import { keluar, masuk, menuKiri, potret, tenang } from './pustaka.mjs';

/** Sidebar sempit sejak halaman pertama, dan pencarian nama perusahaan ke layanan luar dimatikan. */
export async function siapkan(hal) {
  await hal.addInitScript(() => localStorage.setItem('clickerp.sidebar.mode', 'rail'));
  await hal.route('**/autocomplete_by_field*', (r) => r.fulfill({ json: { jsonrpc: '2.0', id: 1, result: [] } }));
  await hal.route('**/iap_enrich_auto*', (r) => r.fulfill({ json: { jsonrpc: '2.0', id: 1, result: false } }));
  if (berjalan.has(hal)) return;
  const kerja = new Set();
  berjalan.set(hal, kerja);
  hal.on('request', (r) => { if (/\/web\/(dataset|action|webclient\/load)/.test(r.url())) kerja.add(r); });
  for (const nama of ['requestfinished', 'requestfailed']) hal.on(nama, (r) => kerja.delete(r));
  const muat = hal.reload.bind(hal);
  hal.reload = async (...a) => { await sepi(hal); return muat(...a); }; // memuat ulang terlalu cepat membatalkan tombol yang baru diklik
}
const berjalan = new WeakMap();
/** Tunggu sampai semua permintaan ke server selesai: di server yang lambat, layar bisa tampak tenang padahal tombolnya belum selesai dikerjakan. */
export async function sepi(hal) {
  for (let hening = 0, i = 0; hening < 3 && i < 600; i++) {
    await hal.waitForTimeout(100);
    hening = berjalan.get(hal)?.size ? 0 : hening + 1;
  }
}
/** Masuk sebagai seseorang, lalu buka satu aplikasi dan (bila ada) menu bilah atasnya. */
export async function sebagai(hal, siapa, aplikasi, ...menu) {
  await siapkan(hal);
  await keluar(hal);
  await masuk(hal, siapa);
  if (aplikasi) {
    const label = hal.locator(`.ck-nav-label:text-is("${aplikasi}")`).first();
    if (!(await label.count())) { // kelompok Sistem (Studio, AI) terlipat sejak awal
      await hal.evaluate(() => localStorage.setItem('clickerp.sidebar.closed', '[]'));
      await hal.reload({ timeout: 60000 }); await sepi(hal); await tenang(hal);
    }
    await menuKiri(hal, aplikasi);
  }
  if (menu.length) await menuLagi(hal, ...menu);
}
/** Menu bilah atas, termasuk yang tersembunyi di balik tombol + pada layar sempit. */
export async function menuLagi(hal, induk, anak) {
  await sepi(hal);
  const biasa = hal.locator('.o_menu_sections').getByText(induk, { exact: true }).first();
  if (await biasa.isVisible().catch(() => false)) await biasa.click();
  else await hal.locator('.o_menu_sections_more').click();
  await hal.waitForTimeout(250);
  if (anak) {
    const pilihan = hal.locator('.o-dropdown--menu');
    const kelompok = pilihan.getByText(induk, { exact: true }).first();
    const tujuan = pilihan.getByText(anak, { exact: true });
    if (!(await tujuan.first().isVisible().catch(() => false)) && await kelompok.isVisible().catch(() => false)) await kelompok.click();
    await tujuan.first().click();
  }
  await sepi(hal);
  await tenang(hal);
}
export async function gulirKe(hal, loc, block = 'center') {
  await loc.evaluate((el, block) => el.scrollIntoView({ block }), block);
  await hal.waitForTimeout(400);
}
export async function gulirAtas(hal) {
  await hal.evaluate(() => document.querySelectorAll('.o_content, .o_form_view, .o_form_sheet_bg, .o_action_manager *').forEach((e) => { if (e.scrollTop) e.scrollTop = 0; }));
  await hal.waitForTimeout(300);
}
export async function tab(hal, nama) {
  await hal.locator('.o_form_view .nav-tabs').getByText(nama, { exact: true }).first().click();
  await tenang(hal);
}
export async function isiKolom(hal, kolom, nilai, wadah = '.o_form_view') {
  await hal.locator(`${wadah} [name=${kolom}] input, ${wadah} [name=${kolom}] textarea`).first().fill(String(nilai));
  await hal.keyboard.press('Tab');
  await tenang(hal);
}
export const diModal = (hal, nama) => hal.locator('.modal').getByRole('button', { name: nama, exact: true }).first();
export async function tekanModal(hal, nama) {
  await diModal(hal, nama).click();
  await hal.waitForSelector('.modal', { state: 'detached', timeout: 30000 });
  await tenang(hal);
}
export async function bukaBaris(hal, teks) {
  await hal.locator('.o_list_view .o_data_row', { hasText: teks }).first().locator('td.o_data_cell:not(.o_boolean_favorite_cell):not(.o_priority_cell)').nth(1).click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
}
/** Tombol menurut teksnya, juga bila ada ikon di depannya. */
export const kancing = (hal, nama, wadah = '.o_form_view') => hal.locator(`${wadah} button:visible, ${wadah} a.btn:visible`).filter({ hasText: new RegExp(`^\\s*${nama.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&')}\\s*$`) }).first();
export async function tekan(hal, nama, wadah) { await kancing(hal, nama, wadah).click(); await sepi(hal); await tenang(hal); }
/** potret() dengan dua pengaman: unsur bertanda harus benar-benar terlihat, dan nama inti ERP tidak boleh ikut terpotret. */
export async function foto(hal, nama, pilihan = {}) {
  await sepi(hal);
  await hal.evaluate(() => { document.activeElement?.blur?.(); getSelection()?.removeAllRanges(); });
  await hal.waitForTimeout(200);
  const daerah = pilihan.potong ?? { x: 0, y: 0, ...hal.viewportSize() };
  const periksa = async () => {
    for (const [i, [apa]] of (pilihan.tanda ?? []).entries()) {
      const loc = typeof apa === 'string' ? hal.locator(apa).first() : apa;
      const k = await loc.boundingBox({ timeout: 10000 });
      const tampil = k && await loc.evaluate((el, [x, y]) => { const t = document.elementFromPoint(x, y); return !!t && (el.contains(t) || t.contains(el)); }, [k.x + k.width / 2, k.y + k.height / 2]);
      if (!tampil || k.y < daerah.y || k.y + k.height > daerah.y + daerah.height) return { i, k, loc };
    }
  };
  let salah = await periksa();
  if (salah) { // coba sekali gulirkan unsur yang belum terlihat ke tengah layar
    await salah.loc.evaluate((el) => el.scrollIntoView({ block: 'center' }));
    await hal.waitForTimeout(400);
    salah = await periksa();
  }
  if (salah) throw new Error(`${nama}: unsur bertanda ${salah.i + 1} tertutup atau di luar gambar (${JSON.stringify(salah.k)})`);
  const bocor = await hal.evaluate(({ x, y, width, height }) => {
    const hasil = [], pejalan = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
    for (let e = pejalan.nextNode(); e; e = pejalan.nextNode()) {
      const teks = [e.placeholder && !e.value ? e.placeholder : '', e.value ?? '', ...[...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.data)].join(' ');
      if (typeof teks !== 'string' || !/odoo/i.test(teks) || !e.checkVisibility?.({ opacityProperty: true, visibilityProperty: true })) continue;
      const k = e.getBoundingClientRect();
      const px = k.x + Math.min(k.width / 2, 40), py = k.y + k.height / 2;
      if (px < x || py < y || px > x + width || py > y + height) continue;
      const atas = document.elementFromPoint(px, py);
      if (atas && (e.contains(atas) || atas.contains(e))) hasil.push(teks.trim().slice(0, 80));
    }
    return hasil;
  }, daerah);
  if (bocor.length) throw new Error(`${nama}: nama inti ERP terlihat: ${bocor.join(' | ')}`);
  await potret(hal, nama, pilihan);
}
