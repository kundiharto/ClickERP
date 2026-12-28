import { bacaSumber, pilihUmum } from '../alat/kasus.mjs';
import { BAGIAN } from './data/bab.mjs';

/** Hanya bab yang sudah ditulis yang masuk navigasi. */
const bab = BAGIAN.map(({ judul, bab }) => ({
  label: judul,
  items: bab.filter((b) => b.siap).map((b) => ({ label: b.judul, slug: b.id })),
})).filter((g) => g.items.length);

const { peran, kasus } = bacaSumber();
const berisi = new Set(pilihUmum(kasus).map((k) => k.primary_role));
const panduan = {
  label: 'Panduan kerja sehari-hari',
  items: [{ label: 'Cari semua panduan', slug: 'panduan' }, ...peran.filter((p) => berisi.has(p.slug)).map((p) => ({ label: p.name, slug: `panduan/${p.slug}` }))],
};

export const sidebar = [...bab.slice(0, 2), panduan, ...bab.slice(2)];
