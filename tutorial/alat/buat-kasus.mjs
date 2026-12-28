// Menulis src/content/docs/panduan/ dari docs/tutorials. Dijalankan sendiri sebelum situs dibangun; hasilnya tidak ikut di git.
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { alamat, bacaSumber, halamanKasus, halamanPeran, pilihUmum } from './kasus.mjs';

const tujuan = resolve(dirname(fileURLToPath(import.meta.url)), '../src/content/docs/panduan');
const { peran, kasus, isi, gambar } = bacaSumber();
const daftar = pilihUmum(kasus), umum = new Set(daftar.map((k) => k.id));

rmSync(tujuan, { recursive: true, force: true });
mkdirSync(tujuan, { recursive: true });
const tulis = (nama, teks) => writeFileSync(resolve(tujuan, `${nama}.mdx`), teks);
for (const p of peran) {
  const milik = daftar.filter((k) => k.primary_role === p.slug);
  if (!milik.length) continue;
  tulis(p.slug, halamanPeran(p, milik));
  milik.forEach((k, i) => tulis(alamat(k.id), halamanKasus(k, isi(k.id), { umum, peran: p.name, gambar: gambar[k.id], sebelum: milik[i - 1], sesudah: milik[i + 1] })));
}
tulis('index', `---
title: Panduan kerja sehari-hari
description: Cari masalah yang sedang Anda hadapi, lalu ikuti langkahnya.
editUrl: false
prev: false
next: false
tableOfContents: false
---
import DaftarKasus from '../../../components/DaftarKasus.astro';

${daftar.length} panduan singkat menurut pekerjaan, dari yang rutin sampai yang jarang terjadi. Isinya sama dengan **Pusat Panduan** di aplikasi, yang bisa dibuka lewat tombol **?**.

<DaftarKasus />

${kasus.length - daftar.length} panduan khusus administrator dan pimpinan hanya tampil di aplikasi, bagi yang berhak.
`);
console.log(`Panduan kerja: ${daftar.length} kasus, ${daftar.filter((k) => gambar[k.id]).length} bergambar.`);
