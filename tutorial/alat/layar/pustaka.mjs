// Alat bantu tangkapan layar. Semua gambar diambil dari server uji (localhost), bukan dibuat tangan.
import { chromium } from 'playwright';
import sharp from 'sharp';
import { readFileSync } from 'node:fs';
import { mkdir } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const ALAMAT = process.env.ALAMAT ?? 'http://localhost:8075';
const SANDI = readFileSync(new URL('../../.sandi-latihan', import.meta.url), 'utf8').trim(); // dibuat server_uji.sh
const GELAP = process.env.TEMA === 'gelap';
const KELUARAN = resolve(dirname(fileURLToPath(import.meta.url)), '../../src/assets/layar');

export async function buka({ lebar = 1280, tinggi = 800 } = {}) {
  const browser = await chromium.launch({ channel: 'chrome' });
  const konteks = await browser.newContext({
    viewport: { width: lebar, height: tinggi }, deviceScaleFactor: 1.5, locale: 'id-ID', timezoneId: 'Asia/Jakarta',
    serviceWorkers: 'block',
  });
  if (GELAP) await konteks.addCookies([{ name: 'color_scheme', value: 'dark', url: ALAMAT }]);
  const hal = await konteks.newPage();
  hal.setDefaultTimeout(6000);
  const galat = [];
  hal.on('pageerror', (e) => galat.push(String(e)));
  return { browser, konteks, hal, galat };
}

export async function masuk(hal, siapa) {
  await hal.goto(`${ALAMAT}/web/login`, { timeout: 60000 });
  await hal.fill('input[name=login]', `${siapa}@sejukkarya.example.com`);
  await hal.fill('input[name=password]', SANDI);
  await hal.click('.oe_login_form button[type=submit]');
  await hal.waitForSelector('.o_web_client', { timeout: 60000 });
  await tenang(hal);
}

/** Tunggu sampai layar berhenti memuat. */
export async function tenang(hal) {
  await hal.waitForLoadState('networkidle', { timeout: 2500 }).catch(() => {});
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

/** Simpan layar sebagai WebP. Akhiran .gelap ditambahkan bila alur dijalankan dengan TEMA=gelap (lihat jepret.sh). */
export async function potret(hal, nama, { tanda = [], potong } = {}) {
  if (tanda.length) await beriTanda(hal, tanda);
  const png = await hal.screenshot({ clip: potong, animations: 'disabled' });
  await hal.evaluate(() => document.getElementById('tanda-tutorial')?.remove());
  const berkas = `${KELUARAN}/${nama}${GELAP ? '.gelap' : ''}.webp`;
  await mkdir(dirname(berkas), { recursive: true });
  const { size } = await sharp(png).webp({ quality: 80, effort: 5 }).toFile(berkas);
  console.log(`${nama} ${(size / 1024).toFixed(0)} KB`);
}

/** Sidebar diciutkan supaya formulir tampil utuh di gambar. */
export async function ciutkanSidebar(hal) {
  await hal.getByRole('button', { name: 'Ciutkan menu' }).click();
  await hal.waitForTimeout(400);
}

/** Gagalkan skrip bila layar tidak menampilkan teks yang dijanjikan tutorial. */
export async function pastikan(hal, pemilih, teks) {
  const isi = (await hal.locator(pemilih).first().innerText()).replace(/\s+/g, ' ');
  for (const t of [].concat(teks)) if (!isi.includes(t)) throw new Error(`Tidak ditemukan "${t}" di ${pemilih}. Isinya: ${isi.slice(0, 600)}`);
  console.log(`cocok: ${[].concat(teks).join(' | ')}`);
}
