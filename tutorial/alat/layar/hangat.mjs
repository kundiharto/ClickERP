// Membangun berkas gaya dan skrip kedua tema satu kali, supaya titik simpan sudah memuatnya. Pakai: alat/layar/hangat.sh [titik]
import { request } from 'playwright';
import { ALAMAT, SANDI } from './pustaka.mjs';

const web = await request.newContext({ baseURL: ALAMAT, timeout: 240000 });
const berkas = (html) => [...new Set([...html.matchAll(/"(\/web\/assets\/[^"]+)"/g)].map((m) => m[1]))];
const bangun = async (html) => { for (const url of berkas(html)) console.log((await web.get(url)).status(), url); };
const masuk = await (await web.get('/web/login')).text();
await bangun(masuk);
const csrf = masuk.match(/name="csrf_token" value="([^"]+)"/)[1];
await web.post('/web/login', { form: { csrf_token: csrf, login: 'ratna@sejukkarya.example.com', password: SANDI } });
for (const tema of ['light', 'dark']) {
  const html = await (await web.get('/odoo', { headers: { Cookie: [...(await web.storageState()).cookies.filter((c) => c.name !== 'color_scheme').map((c) => `${c.name}=${c.value}`), `color_scheme=${tema}`].join('; ') } })).text();
  if (!html.includes('web.assets_web')) throw new Error('Gagal masuk sebagai Ratna.');
  await bangun(html);
}
await web.dispose();
