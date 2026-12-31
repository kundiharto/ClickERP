// Alat bantu tangkapan layar. Semua gambar diambil dari server uji (localhost), bukan dibuat tangan.
import { chromium } from 'playwright';
import sharp from 'sharp';
import { readFileSync } from 'node:fs';
import { mkdir } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const ALAMAT = process.env.ALAMAT ?? 'http://localhost:8075';
export const SANDI = readFileSync(new URL('../../.sandi-latihan', import.meta.url), 'utf8').trim(); // dibuat server_uji.sh
const GELAP = process.env.TEMA === 'gelap';
const DUA = !process.env.TEMA; // bawaan: kedua tema dalam satu jalan
export const KELUARAN = resolve(dirname(fileURLToPath(import.meta.url)), '../../src/assets/layar');

export async function buka({ lebar = 1280, tinggi = 800 } = {}) {
  const browser = await chromium.launch({ channel: 'chrome' });
  const konteks = await browser.newContext({
    viewport: { width: lebar, height: tinggi }, deviceScaleFactor: 1.5, locale: 'id-ID', timezoneId: 'Asia/Jakarta',
    serviceWorkers: 'block',
  });
  if (GELAP) await konteks.addCookies([{ name: 'color_scheme', value: 'dark', url: ALAMAT }]);
  const hal = await konteks.newPage();
  hal.setDefaultTimeout(30000);
  // Tindakan penting ditanyakan dulu; alat potret selalu menyetujuinya.
  const tanya = hal.locator('.modal:has(.o_clickerp_confirm) .modal-footer button').first();
  await hal.addLocatorHandler(tanya, async () => { await tanya.click(); });
  const galat = [];
  hal.on('pageerror', (e) => galat.push(String(e)));
  return { browser, konteks, hal, galat };
}

export async function masuk(hal, siapa) {
  await hal.goto(`${ALAMAT}/web/login`, { timeout: 60000 });
  const lain = hal.getByText('Gunakan user lain'); // tampil bila beberapa akun pernah masuk di peramban ini
  const email = hal.locator('input[name=login]');
  for (let i = 0; i < 40 && !(await email.isVisible()); i++) {
    if (await lain.isVisible()) await lain.click().catch(() => {});
    await hal.waitForTimeout(250);
  }
  await hal.fill('input[name=login]', `${siapa}@sejukkarya.example.com`);
  await hal.fill('input[name=password]', SANDI);
  await hal.click('.oe_login_form button[type=submit]', { timeout: 60000 });
  await hal.waitForSelector('.o_web_client', { timeout: 180000 });
  await tenang(hal);
}

/** Tunggu sampai layar berhenti memuat. */
export async function tenang(hal) {
  // Jaringan tidak pernah benar-benar hening (bus notifikasi), jadi tunggu sampai isi halaman berhenti berubah 500 ms.
  await hal.evaluate(() => new Promise((selesai) => {
    let jam = setTimeout(akhir, 500);
    const pantau = new MutationObserver(() => { clearTimeout(jam); jam = setTimeout(akhir, 500); });
    const batas = setTimeout(akhir, 4000);
    function akhir() { clearTimeout(jam); clearTimeout(batas); pantau.disconnect(); selesai(); }
    pantau.observe(document.body, { childList: true, subtree: true, characterData: true });
  })).catch(() => {});
  await hal.waitForFunction(() => !document.querySelector('.o_loading_indicator, .o_blockUI'), null, { timeout: 15000 }).catch(() => {});
  await hal.waitForTimeout(350);
}

/** Bulatan bernomor di atas unsur yang dibahas. tanda = [[pemilih | Locator, posisi?], ...] */
async function beriTanda(hal, tanda) {
  const titik = [];
  for (const [apa, posisi = 'kiri'] of tanda) {
    const loc = typeof apa === 'string' ? hal.locator(apa).first() : apa;
    const k = await loc.boundingBox();
    if (!k) throw new Error(`Unsur untuk tanda ${titik.length + 1} tidak terlihat: ${apa}`);
    titik.push({ ...k, posisi });
  }
  await hal.evaluate((titik) => {
    const wadah = document.createElement('div');
    wadah.id = 'tanda-tutorial';
    titik.forEach((t, i) => {
      const x = t.posisi === 'kanan' ? t.x + t.width + 4 : t.posisi === 'dalam' ? t.x + t.width - 30 : t.x - 30;
      const y = t.posisi === 'atas' ? t.y - 30 : t.posisi === 'bawah' ? t.y + t.height - 6 : t.posisi === 'dalam' ? t.y + t.height - 34 : t.y + t.height / 2 - 13;
      const kotak = document.createElement('div');
      kotak.style.cssText = `position:fixed;z-index:99998;left:${t.x - 4}px;top:${t.y - 4}px;width:${t.width + 8}px;height:${t.height + 8}px;border:2px solid #d9481f;border-radius:9px;pointer-events:none`;
      const b = document.createElement('div');
      b.textContent = i + 1;
      b.style.cssText = `position:fixed;z-index:99999;left:${Math.max(2, ['atas', 'bawah'].includes(t.posisi) ? t.x : x)}px;top:${Math.max(2, y)}px;width:26px;height:26px;border-radius:50%;background:#d9481f;color:#fff;font:700 14px/26px Inter,sans-serif;text-align:center;box-shadow:0 0 0 2px #fff`;
      wadah.append(kotak, b);
    });
    document.body.append(wadah);
  }, titik);
}

/** Simpan layar sebagai WebP. Bawaannya dua gambar: terang dan .gelap. TEMA=terang atau TEMA=gelap mengambil satu saja. */
export async function potret(hal, nama, { tanda = [], potong } = {}) {
  await hal.mouse.move(1279, 799); // gelembung keterangan tidak ikut terpotret
  await hal.waitForTimeout(250);
  if (tanda.length) await beriTanda(hal, tanda);
  const simpan = async (akhiran) => {
    const png = await hal.screenshot({ clip: potong, animations: 'disabled' });
    const berkas = `${KELUARAN}/${nama}${akhiran}.webp`;
    await mkdir(dirname(berkas), { recursive: true });
    const { size } = await sharp(png).webp({ quality: 80, effort: 5 }).toFile(berkas);
    console.log(`${nama}${akhiran} ${(size / 1024).toFixed(0)} KB`);
  };
  await simpan(GELAP ? '.gelap' : '');
  if (DUA) {
    if (await hal.locator('canvas:visible').count()) console.log(`PERIKSA: ${nama} memuat kanvas; warna grafiknya ikut tema saat halaman dimuat. Ulangi dengan TEMA=gelap.`);
    await gantiTema(hal, true);
    await simpan('.gelap');
    await gantiTema(hal, false);
  }
  await hal.evaluate(() => document.getElementById('tanda-tutorial')?.remove());
}

/** Tema gelap hanya berbeda berkas gaya, jadi bisa ditukar tanpa memuat ulang halaman dan tanpa mengulang alurnya. */
let gayaGelap;
async function gantiTema(hal, gelap) {
  const konteks = hal.context();
  if (gelap && !gayaGelap && await hal.locator('link[href*="web.assets_web.min.css"]').count()) {
    await konteks.addCookies([{ name: 'color_scheme', value: 'dark', url: ALAMAT }]);
    gayaGelap = (await (await konteks.request.get(`${ALAMAT}/odoo`, { timeout: 120000 })).text()).match(/\/web\/assets\/[^"]*web\.assets_web_dark\.min\.css/)?.[0];
    await konteks.addCookies([{ name: 'color_scheme', value: 'light', url: ALAMAT }]);
    if (!gayaGelap) throw new Error('Berkas gaya tema gelap tidak ditemukan.');
  }
  await hal.evaluate(async ([gelap, url]) => {
    if (document.body.classList.contains('ck-login')) return document.body.classList.toggle('ck-login-dark', gelap);
    const terang = document.querySelector('link[href*="web.assets_web.min.css"]');
    if (!terang || !url) return;
    let g = document.getElementById('gaya-gelap');
    if (gelap && !g) {
      g = Object.assign(document.createElement('link'), { id: 'gaya-gelap', rel: 'stylesheet', href: url });
      await new Promise((beres, gagal) => { g.onload = beres; g.onerror = gagal; terang.after(g); });
    }
    if (g) g.disabled = !gelap;
    terang.disabled = gelap;
  }, [gelap, gayaGelap]);
  await hal.waitForTimeout(400);
}

/** Sidebar diciutkan supaya formulir tampil utuh di gambar. */
export async function ciutkanSidebar(hal) {
  const b = hal.getByRole('button', { name: 'Ciutkan menu' });
  if (await b.isVisible()) await b.click();
  await hal.waitForTimeout(400);
}

/** Gagalkan skrip bila layar tidak menampilkan teks yang dijanjikan tutorial. */
export async function pastikan(hal, pemilih, teks) {
  const cari = [].concat(teks);
  let isi, kurang;
  for (let i = 0; i < 40; i++) { // menyimpan bisa lama bila komputer sibuk
    isi = (await hal.locator(pemilih).first().innerText()).replace(/\s+/g, ' ');
    kurang = cari.find((t) => !isi.includes(t));
    if (!kurang) return console.log(`cocok: ${cari.join(' | ')}`);
    await hal.waitForTimeout(500);
  }
  throw new Error(`Tidak ditemukan "${kurang}" di ${pemilih}. Isinya: ${isi.slice(0, 600)}`);
}

export const menuKiri = async (hal, nama) => { await hal.locator('.ck-nav a, .ck-nav button').filter({ has: hal.locator(`.ck-nav-label:text-is("${nama}")`) }).first().click(); await tenang(hal); };
export const tombol = (hal, nama, wadah = '.o_form_view') => hal.locator(wadah).getByRole('button', { name: nama, exact: true }).first();
export const simpanForm = async (hal) => { await hal.locator('.o_form_button_save').click(); await tenang(hal); };
/** Kotak "Langkah Anda" baru berganti setelah halaman dimuat ulang. */
export async function muatUlang(hal) {
  await hal.reload({ timeout: 60000 });
  await hal.waitForSelector('.o_form_view, .o_list_view, .o_kanban_view', { timeout: 60000 });
  await tenang(hal);
}
export async function pilih(hal, kolom, cari, teks = cari) {
  await hal.locator(`div[name=${kolom}] input`).first().fill(cari);
  await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: teks }).first().click();
  await tenang(hal);
}
/** Isi baris produk satu per satu. produk = [[kata cari, jumlah], ...] */
export async function isiBaris(hal, tombolTambah, produk, kolomJumlah) {
  for (const [n, [cari, jumlah]] of produk.entries()) {
    await hal.getByText(tombolTambah, { exact: true }).first().click();
    await hal.waitForFunction((n) => {
      const b = document.querySelectorAll('.o_field_x2many .o_data_row');
      return b.length === n + 1 && b[n].contains(document.activeElement);
    }, n);
    await hal.locator('.o_selected_row td.o_data_cell input').first().pressSequentially(cari, { delay: 30 });
    await hal.locator('.o-autocomplete--dropdown-menu a', { hasText: cari }).first().click();
    await tenang(hal);
    await hal.locator(`.o_selected_row [name=${kolomJumlah}] input`).fill(String(jumlah));
    await hal.keyboard.press('Tab');
    await tenang(hal);
  }
}
/** Bungkus satu alur: buka peramban, jalankan, laporkan galat, tutup. */
export async function alur(jalankan) {
  const { browser, hal, galat } = await buka();
  try {
    await jalankan(hal);
    console.log('galat peramban:', galat.length ? galat : 'tidak ada');
  } catch (e) {
    await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/gagal.png` }).catch(() => {}); // jangan menutupi galat aslinya
    throw e;
  } finally { await browser.close(); }
}
export async function keluar(hal) { await hal.context().clearCookies({ name: 'session_id' }); }
/** Menu di bilah atas aplikasi, mis. menuAtas(hal, 'Operasi', 'Shop Floor'). */
export async function menuAtas(hal, induk, anak) {
  await hal.locator('.o_menu_sections').getByText(induk, { exact: true }).first().click();
  if (anak) await hal.locator('.o-dropdown--menu').getByText(anak, { exact: true }).first().click();
  await tenang(hal);
}
export const baru = async (hal) => { await hal.locator('.o_control_panel').getByRole('button', { name: 'Baru', exact: true }).click(); await tenang(hal); };
