// Buka tiap halaman di desktop dan HP, terang dan gelap: tidak boleh melebar, galat, atau gagal memuat gambar.
// Pakai: SITUS_UJI=http://localhost:4321/ClickERP/ node alat/periksa-tampilan.mjs [folder-potret]
import { mkdirSync } from 'node:fs';
import { chromium } from 'playwright';
import { SEMUA_BAB } from '../src/data/bab.mjs';
const situs = process.env.SITUS_UJI ?? 'http://localhost:4321/ClickERP/';
const keluar = process.argv[2];
if (keluar) mkdirSync(keluar, { recursive: true });
const halaman = ['', ...SEMUA_BAB.filter((b) => b.siap).map((b) => `${b.id}/`)];
const browser = await chromium.launch({ channel: 'chrome' });
const salah = [];
await Promise.all([[1280, 900], [390, 844]].flatMap(([width, height]) => ['light', 'dark'].map(async (colorScheme) => {
  const konteks = await browser.newContext({ viewport: { width, height }, colorScheme });
  const hal = await konteks.newPage();
  const cap = `${width}-${colorScheme}`;
  hal.on('console', (m) => m.type() === 'error' && salah.push(`${cap} ${hal.url()}: ${m.text()}`));
  hal.on('pageerror', (e) => salah.push(`${cap} ${hal.url()}: ${e}`));
  for (const h of halaman) {
    await hal.goto(situs + h);
    await hal.evaluate(async () => {
      document.querySelectorAll('img').forEach((i) => { i.loading = 'eager'; });
      await Promise.all([...document.images].filter((i) => i.offsetParent).map((i) => i.decode().catch(() => {})));
    });
    const s = await hal.evaluate(() => ({
      lebih: document.documentElement.scrollWidth - innerWidth,
      gambar: [...document.images].filter((i) => i.offsetParent && !i.naturalWidth).map((i) => i.src),
    }));
    if (s.lebih > 0) salah.push(`${cap} ${h}: melebar ${s.lebih}px`);
    if (s.gambar.length) salah.push(`${cap} ${h}: gambar gagal ${s.gambar}`);
    if (keluar) await hal.screenshot({ path: `${keluar}/${cap}-${h.replaceAll('/', '_') || 'beranda'}.png`, fullPage: true });
  }
})));
await browser.close();
if (salah.length) { console.error(salah.join('\n')); process.exit(1); }
console.log(`Beres: ${halaman.length} halaman di 4 tampilan.`);
