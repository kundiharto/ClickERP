// Periksa semua tautan, jangkar, dan gambar pada hasil bangunan (dist/).
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const dist = resolve(dirname(fileURLToPath(import.meta.url)), '../dist');
const DASAR = (process.env.DASAR ?? '/ClickERP').replace(/\/$/, '');
const berkas = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? berkas(join(d, e.name)) : [join(d, e.name)]));
const html = berkas(dist).filter((f) => f.endsWith('.html'));
const isi = new Map(html.map((f) => [f, readFileSync(f, 'utf8')]));
const rusak = [], luar = new Set();
let n = 0;
for (const [f, teks] of isi) {
  if (f.endsWith('404.html')) continue;
  const halaman = new URL(`http://x${DASAR}/${relative(dist, f).replace(/index\.html$/, '')}`);
  const bersih = teks.replace(/<script[\s\S]*?<\/script>/g, '');
  const tujuan = [...bersih.matchAll(/\s(?:href|src)="([^"]+)"/g)].map((m) => m[1]);
  for (const [, s] of bersih.matchAll(/\ssrcset="([^"]+)"/g)) tujuan.push(...s.split(',').map((x) => x.trim().split(' ')[0]));
  for (const t of tujuan) {
    if (/^(data|mailto|tel):/.test(t)) continue;
    const u = new URL(t.replaceAll('&amp;', '&'), halaman);
    if (u.host !== 'x') { if (u.host !== 'kundiharto.github.io') luar.add(u.href); continue; }
    n++;
    let p = u.pathname.startsWith(`${DASAR}/`) ? join(dist, decodeURIComponent(u.pathname.slice(DASAR.length))) : null;
    if (p && existsSync(p) && statSync(p).isDirectory()) p = join(p, 'index.html');
    if (!p || !existsSync(p)) rusak.push(`${relative(dist, f)} -> ${t}`);
    else if (u.hash && isi.has(p) && !isi.get(p).includes(`id="${decodeURIComponent(u.hash.slice(1))}"`)) rusak.push(`${relative(dist, f)} -> ${t} (jangkar tidak ada)`);
  }
}
if (rusak.length) { console.error(`Tautan rusak:\n${rusak.join('\n')}`); process.exit(1); }
console.log(`Beres: ${n} tautan dan gambar di ${html.length - 1} halaman.\nTautan luar (periksa sendiri): ${[...luar].join(' ')}`);
