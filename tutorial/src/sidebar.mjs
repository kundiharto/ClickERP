import { BAGIAN } from './data/bab.mjs';

/** Hanya bab yang sudah ditulis yang masuk navigasi. */
export const sidebar = BAGIAN.map(({ judul, bab }) => ({
  label: judul,
  items: bab.filter((b) => b.siap).map((b) => ({ label: b.judul, slug: b.id })),
})).filter((g) => g.items.length);
