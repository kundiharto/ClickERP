// Fungsi tambahan untuk gambar Pusat Panduan (docs/tutorials/gambar.json). Dasarnya tetap pustaka.mjs dan bantu-jual.mjs.
// Nomor rekaman dibaca dari keluaran skrip data: ./server_uji.sh shell alat/data/70_panduan_jual.py | grep ^GAMBAR > alat/data/.id-panduan
import { readFileSync } from 'node:fs';
import { ALAMAT, potret, tenang } from './pustaka.mjs';
import { sebagai, sepi } from './bantu-jual.mjs';

const baris = readFileSync(new URL('../data/.id-panduan', import.meta.url), 'utf8').split('\n').filter((b) => b.startsWith('GAMBAR '));
export const nomor = Object.fromEntries(baris.map((b) => b.split(' ').slice(1, 3)));

let siapa;
/** Buka satu alamat sebagai seseorang. Masuk ulang hanya bila orangnya berganti. */
export async function buka(hal, orang, alamat) {
  if (siapa !== orang) { await sebagai(hal, orang); siapa = orang; }
  await hal.goto(`${ALAMAT}/odoo/${alamat}`, { timeout: 90000 });
  await hal.waitForSelector('.o_action_manager > *', { timeout: 90000 });
  await beres(hal);
}
export async function beres(hal) { await sepi(hal); await tenang(hal); }
export const kancing = (hal, nama) => hal.getByRole('button', { name: nama, exact: true }).first();
export async function klik(hal, nama) { await kancing(hal, nama).click(); await beres(hal); }
export const foto = async (hal, nama, tanda = [], lain = {}) => { await beres(hal); await potret(hal, `panduan/${nama}`, { tanda, ...lain }); };
/** Setiap gambar dikerjakan sendiri, supaya satu yang gagal tidak membatalkan yang lain. HANYA=kode memotret satu saja. */
export async function semua(hal, daftar) {
  const gagal = [];
  for (const [kode, kerja] of Object.entries(daftar)) {
    if (process.env.HANYA && !process.env.HANYA.split(',').includes(kode)) continue;
    try { await kerja(); } catch (e) {
      gagal.push(kode);
      console.log(`GAGAL ${kode}: ${String(e.message).split('\n')[0].slice(0, 200)}`);
      await hal.screenshot({ path: `${process.env.KERJA ?? '/tmp'}/gagal-${kode}.png` }).catch(() => {});
      siapa = undefined;
    }
  }
  console.log(gagal.length ? `gagal: ${gagal.join(', ')}` : 'semua berhasil');
}
