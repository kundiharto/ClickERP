// Mengubah kasus Pusat Panduan (docs/tutorials) menjadi halaman situs. Satu sumber, jadi situs dan aplikasi tidak berbeda isi.
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const SUMBER = resolve(dirname(fileURLToPath(import.meta.url)), '../../docs/tutorials');

export const LEVEL = { L1: 'Rutin harian', L2: 'Berkala dan lintas bagian', L3: 'Kejadian khusus', L4: 'Kendali dan strategi' };
const JUDUL = {
  2: 'Contoh Kejadian',
  3: 'Latihan',
  4: 'Langkah Penyelesaian',
  5: 'Aturan yang Berlaku',
  6: 'Bila Ada yang Tidak Beres',
  7: 'Periksa Sebelum Selesai',
};
// Daftar yang diizinkan, bukan yang dilarang: jenis akses baru tidak ikut terbit sampai ditulis di sini.
const UMUM = new Set(['all_internal', 'role_restricted']);

export const alamat = (id) => id.toLowerCase();
export const pilihUmum = (semua) => semua.filter((k) => UMUM.has(k.visibility) && k.availability === 'ready');

export function bacaSumber() {
  const indeks = JSON.parse(readFileSync(resolve(SUMBER, '_index/tutorials_index.json'), 'utf8'));
  const letak = new Map();
  for (const d of ['end-to-end', ...readdirSync(resolve(SUMBER, 'roles')).map((r) => `roles/${r}`)])
    for (const f of readdirSync(resolve(SUMBER, d))) if (f.endsWith('.md')) letak.set(f.slice(0, -3), resolve(SUMBER, d, f));
  const isi = (id) => readFileSync(letak.get(id), 'utf8').replace(/^---\n[\s\S]*?\n---\n/, '');
  const gambar = JSON.parse(readFileSync(resolve(SUMBER, 'gambar.json'), 'utf8'));
  return { peran: indeks.roles, kasus: indeks.tutorials, isi, gambar };
}

const aman = (teks) => teks.replace(/[{}]/g, '\\$&').replace(/</g, '&lt;');
/** Jalankan `f` hanya di luar kode, karena di dalam kode tanda apa pun ditulis apa adanya. */
const luarKode = (teks, f) => teks.split(/(```[\s\S]*?```|`[^`\n]*`)/).map((p, i) => (i % 2 ? p : f(p))).join('');

export function ubahIsi(isi, umum) {
  return luarKode(isi, (p) => aman(p)
    .replace(/\[([^\]]+)\]\(\/help\/([A-Z0-9-]+)\)/g, (_, teks, id) => (umum.has(id) ? `[${teks}](../${alamat(id)}/)` : teks))
    .replace(/\[([^\]]+)\]\(\/odoo\/[^)]*\)/g, '**$1**')
    .replace(/^## 1\. .*\n+/m, '')
    .replace(/^## (\d)\. .*$/gm, (baris, n) => `## ${JUDUL[n] ?? baris.slice(6)}`)
    .replace(/^\| \| \|$/m, '| Tentang | Isinya |'));
}

const KETERANGAN = 'Layarnya seperti ini. Nama dan angkanya dari perusahaan contoh, dan nomor di gambar bukan nomor langkah.';
const kutip = (s) => JSON.stringify(s);
const atribut = (s) => s.replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;');
const layar = ({ nama, alt }) => `<Layar nama="${nama}" alt="${atribut(alt)}" />`;
const tetangga = (kunci, k) => (k ? `${kunci}:\n  link: "../${alamat(k.id)}/"\n  label: ${kutip(k.title)}` : `${kunci}: false`);

export function halamanKasus(k, isi, { umum, gambar = [], sebelum = null, sesudah = null, peran = '' }) {
  let badan = ubahIsi(isi, umum).trim();
  if (gambar.length) {
    // Sesudah langkahnya, supaya urutan kerjanya terbaca lebih dulu.
    const awal = badan.indexOf(`## ${JUDUL[4]}\n`);
    if (awal < 0) throw new Error(`${k.id}: tidak ada bagian ${JUDUL[4]} untuk gambarnya`);
    const berikut = badan.indexOf('\n## ', awal + 4), akhir = berikut < 0 ? badan.length : berikut;
    badan = `${badan.slice(0, akhir).trimEnd()}\n\n${KETERANGAN}\n\n${gambar.map(layar).join('\n\n')}\n${badan.slice(akhir)}`;
  }
  const letak = k.menu_paths.length ? `**Letak menu:** ${k.menu_paths.map((m) => aman(m)).join(' · ')}\n\n` : '';
  return `---
title: ${kutip(k.title)}
description: ${kutip(k.summary)}
editUrl: false
lastUpdated: ${k.last_verified_at}
tableOfContents:
  maxHeadingLevel: 2
${tetangga('prev', sebelum)}
${tetangga('next', sesudah)}
---
${gambar.length ? "import Layar from '../../../components/Layar.astro';\n" : ''}
<p class="kasus-asal not-content"><a href="../">Panduan kerja</a><a href={"../${k.primary_role}/"}>${aman(peran || k.primary_role)}</a><span>${LEVEL[k.level]}</span><span>${k.id}</span></p>

${aman(k.summary)}

${letak}${badan}
`;
}

export function halamanPeran(peran, daftar) {
  const urut = Object.keys(LEVEL).map((l) => [l, daftar.filter((k) => k.level === l)]).filter(([, d]) => d.length);
  return `---
title: ${kutip(peran.name)}
description: ${kutip(peran.summary)}
editUrl: false
prev: false
next: false
---

${aman(peran.summary)}

${urut.map(([l, d]) => `## ${LEVEL[l]}\n\n${d.map((k) => `- [${aman(k.title)}](../${alamat(k.id)}/)<br />${aman(k.problem)}`).join('\n')}`).join('\n\n')}
`;
}
