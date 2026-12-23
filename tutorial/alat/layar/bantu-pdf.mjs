// Membuat PDF contoh sederhana untuk bab Dokumen dan Tanda tangan, supaya tidak ada berkas asli yang dipakai.
import { chromium } from 'playwright';

export async function pdfContoh(nama, isi) {
  const peramban = await chromium.launch({ channel: 'chrome' });
  const hal = await peramban.newPage();
  await hal.setContent(`<html lang="id"><style>body{font:14px/1.7 Arial;margin:60px;color:#222}h1{font-size:24px}</style><body>${isi}</body></html>`);
  const path = `${process.env.KERJA ?? '/tmp'}/${nama}`;
  await hal.pdf({ path, format: 'A4' });
  await peramban.close();
  return path;
}
