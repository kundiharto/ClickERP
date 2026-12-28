// Tes pembuat halaman panduan kerja. Pakai: node --test alat/
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { test } from 'node:test';
import { bacaSumber, halamanKasus, halamanPeran, pilihUmum, ubahIsi } from './kasus.mjs';

const kasus = (id, lain = {}) => ({ id, title: `Judul ${id}`, summary: 'Ringkasnya.', problem: 'Masalahnya.', primary_role: 'gudang', level: 'L1', visibility: 'role_restricted', availability: 'ready', menu_paths: ['Inventaris ▸ Transfer'], last_verified_at: '2026-12-28', tags: [], ...lain });
const ISI = `
## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Gudang |

## 2. Skenario Lapangan

Barang datang.

## 4. Langkah Penyelesaian & Titik Estafet

1. Klik **Validasi**. Lanjut ke [penerimaan](/help/GDG-L1-02) atau [kunci buku](/help/ITM-L4-01).
2. Buka [Peringatan Mutu](/odoo/action-clickerp_quality.action_quality_alert).

## 7. Checklist Selesai dengan Benar

- [ ] Nilai {x} < 5, tetapi \`{kode} <b>\` dibiarkan.
`;

test('kasus administrator dan manajemen tidak pernah tampil', () => {
  const semua = [kasus('A'), kasus('B', { visibility: 'admin_only' }), kasus('C', { visibility: 'management_only' }), kasus('D', { visibility: 'all_internal' }), kasus('E', { visibility: 'jenis_baru' }), kasus('F', { availability: 'planned' })];
  assert.deepEqual(pilihUmum(semua).map((k) => k.id), ['A', 'D']);
});

test('tautan ke kasus lain mengikuti situs, yang tertutup menjadi teks', () => {
  const hasil = ubahIsi(ISI, new Set(['GDG-L1-02']));
  assert.match(hasil, /\[penerimaan\]\(\.\.\/gdg-l1-02\/\)/);
  assert.match(hasil, /atau kunci buku\./);
  assert.match(hasil, /Buka \*\*Peringatan Mutu\*\*\./);
  assert.doesNotMatch(hasil, /\/help\/|odoo/i);
});

test('judul bagian tanpa nomor, dan tanda khusus aman untuk MDX', () => {
  const hasil = ubahIsi(ISI, new Set());
  assert.doesNotMatch(hasil, /Kartu Identitas|## \d/);
  assert.match(hasil, /\n## Langkah Penyelesaian\n/);
  assert.match(hasil, /Nilai \\\{x\\\} &lt; 5/);
  assert.match(hasil, /`\{kode\} <b>`/);
});

test('gambar dipasang sesudah langkahnya, sebelum bagian berikutnya', () => {
  const hasil = halamanKasus(kasus('GDG-L1-01'), ISI, { umum: new Set(), gambar: [{ nama: 'gudang/01', alt: 'Daftar "transfer" yang siap', }] });
  assert.match(hasil, /Peringatan Mutu\*\*\.\n\nLayarnya seperti ini\.[^\n]+\n\n<Layar nama="gudang\/01" alt="Daftar &quot;transfer&quot; yang siap" \/>\n\n## Periksa Sebelum Selesai/);
});

test('kepala halaman memuat tanggal periksa dan tetangga satu peran', () => {
  const hasil = halamanKasus(kasus('GDG-L1-02', { title: 'Dua: "uji"' }), ISI, { umum: new Set(), sebelum: kasus('GDG-L1-01'), sesudah: null });
  assert.match(hasil, /^---\ntitle: "Dua: \\"uji\\""\n/);
  assert.match(hasil, /lastUpdated: 2026-12-28/);
  assert.match(hasil, /prev:\n  link: "\.\.\/gdg-l1-01\/"/);
  assert.match(hasil, /next: false/);
});

test('halaman peran memuat semua kasusnya menurut level', () => {
  const hasil = halamanPeran({ slug: 'gudang', name: 'Gudang', summary: 'Menerima barang.' }, [kasus('GDG-L2-01', { level: 'L2' }), kasus('GDG-L1-01')]);
  assert.ok(hasil.indexOf('gdg-l1-01') < hasil.indexOf('gdg-l2-01'));
  assert.match(hasil, /## Rutin harian/);
});

test('semua kasus di sumber bisa dibuat, dan yang tertutup tidak bocor', () => {
  const { kasus: semua, isi, gambar } = bacaSumber();
  const umum = pilihUmum(semua), boleh = new Set(umum.map((k) => k.id));
  assert.ok(umum.length > 100);
  const tertutup = semua.filter((k) => !boleh.has(k.id));
  assert.ok(tertutup.length > 0);
  for (const k of umum) {
    const h = halamanKasus(k, isi(k.id), { umum: boleh, gambar: gambar[k.id] });
    assert.doesNotMatch(h, /odoo|\/help\/|FRIC-|Peluang Penyederhanaan/i, k.id);
    for (const t of tertutup) assert.ok(!h.includes(t.title) && !h.toLowerCase().includes(`${t.id.toLowerCase()}/`), `${k.id} memuat ${t.id}`);
  }
});

test('setiap gambar ada dalam versi terang dan gelap, punya teks alternatif, dan kasusnya ada', () => {
  const { kasus: semua, gambar } = bacaSumber(), ada = new Set(semua.map((k) => k.id));
  assert.ok(Object.keys(gambar).length > 50);
  for (const [id, daftar] of Object.entries(gambar)) {
    assert.ok(ada.has(id), `kasus tidak ada: ${id}`);
    for (const { nama, alt } of daftar) {
      assert.ok(alt?.length >= 15, `${id}: ${nama} tanpa teks alternatif yang jelas`);
      for (const a of ['', '.gelap']) assert.ok(existsSync(new URL(`../src/assets/layar/${nama}${a}.webp`, import.meta.url)), `${id}: gambar tidak ada: ${nama}${a}`);
    }
  }
});
