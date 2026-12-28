// Pemeriksaan isi tutorial. Pakai: node alat/periksa.mjs [berkas-daftar-modul-terpasang]
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { SEMUA_BAB, cariBab } from '../src/data/bab.mjs';
import { BAWAAN, CLICKERP, PENDUKUNG } from '../src/data/cakupan.mjs';

const akar = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const salah = [];

// 1. Semua modul terpasang ada di peta cakupan, dan sebaliknya.
const baca = (f) => readFileSync(f, 'utf8').split(/\s+/).filter(Boolean);
const addons = readdirSync(resolve(akar, '../addons')).filter((n) => n.startsWith('clickerp_'));
const terpasang = new Set([...addons, ...baca(process.argv[2] ?? resolve(akar, 'alat/aplikasi.txt'))]);
const peta = { ...CLICKERP, ...BAWAAN, ...PENDUKUNG };
for (const m of terpasang) if (!peta[m]) salah.push(`Modul belum dipetakan: ${m}`);
if (process.argv[2]) for (const m of Object.keys(peta)) if (!terpasang.has(m)) salah.push(`Dipetakan tetapi tidak terpasang: ${m}`);
for (const [m, v] of Object.entries(peta)) if (!cariBab(Array.isArray(v) ? v[1] : v)) salah.push(`${m} menunjuk bab yang tidak ada: ${v}`);

// 2. Bab bertanda siap punya halaman, dan halaman punya entri.
const halaman = (d) => readdirSync(resolve(akar, 'src/content/docs', d), { withFileTypes: true })
  .filter((e) => d || e.name !== 'panduan') // dibuat dari docs/tutorials dan diperiksa di sana
  .flatMap((e) => (e.isDirectory() ? halaman(`${d}${e.name}/`) : [`${d}${e.name.replace(/\.mdx?$/, '')}`]));
const ada = new Set(halaman(''));
for (const b of SEMUA_BAB) if (Boolean(b.siap) !== ada.has(b.id)) salah.push(`Status bab tidak cocok dengan berkasnya: ${b.id}`);

// 3. Isi: tidak menyebut inti ERP; gambar ada dalam versi terang dan gelap serta punya teks alternatif.
for (const id of ada) {
  const f = [`${id}.mdx`, `${id}.md`].map((n) => resolve(akar, 'src/content/docs', n)).find(existsSync);
  const isi = readFileSync(f, 'utf8');
  if (/odoo/i.test(isi)) salah.push(`${id}: menyebut inti ERP`);
  for (const [tag] of isi.matchAll(/<Layar[\s\S]*?\/>/g)) {
    const nama = /nama="([^"]+)"/.exec(tag)?.[1];
    if (!/alt="[^"]{15,}"/.test(tag)) salah.push(`${id}: ${nama} tanpa teks alternatif yang jelas`);
    for (const a of ['', '.gelap']) if (!existsSync(resolve(akar, `src/assets/layar/${nama}${a}.webp`))) salah.push(`${id}: gambar tidak ada: ${nama}${a}`);
  }
}
if (salah.length) { console.error(salah.join('\n')); process.exit(1); }
console.log(`Beres: ${terpasang.size} modul terpetakan, ${ada.size} halaman, ${SEMUA_BAB.length} bab direncanakan.`);
