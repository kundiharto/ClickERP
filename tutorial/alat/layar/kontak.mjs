// Bab "Kontak dan alamat": Dimas nyaris mencatat klinik dua kali, lalu mencatat pelanggan baru beserta alamatnya. Mulai dari "awal".
import { alur, baru, menuKiri, pastikan, simpanForm, tenang } from './pustaka.mjs';
import { diModal, foto, gulirAtas, gulirKe, isiKolom, kancing, sebagai, tekan, tekanModal } from './bantu-jual.mjs';

const ALAMAT_WA = 'Jl. Contoh Melati No. 17, Kota Bandung, Jawa Barat 40114';

await alur(async (hal) => {
  await sebagai(hal, 'dimas', 'Kontak');
  const form = hal.locator('.o_form_view');
  const klik = (nama) => tekan(hal, nama);
  const nama = form.locator('[name=name] input').first();

  // Nama salah ketik: kontak serupa langsung ditunjukkan
  await baru(hal);
  await nama.fill('PT Klinik Sehat Bersma');
  await hal.keyboard.press('Tab');
  await form.getByText('Duplicate Radar').waitFor();
  await isiKolom(hal, 'website', 'https://kliniksehat.example.com');
  await pastikan(hal, '.o_form_view', ['PT Klinik Sehat Bersama', 'Sangat mirip', 'Tetap buat baru']);
  await gulirAtas(hal);
  await foto(hal, 'kontak/01-radar', { tanda: [[nama], [kancing(hal, 'Pakai data yang ada'), 'bawah'], [kancing(hal, 'Tetap buat baru'), 'kanan']] });
  await klik('Pakai data yang ada');
  await tekanModal(hal, 'Buang perubahan');
  await pastikan(hal, '.o_form_view', ['Laras Anggraini']);

  // Pelanggan baru, alamatnya ditempel dari pesan WhatsApp
  await menuKiri(hal, 'Kontak');
  await baru(hal);
  await nama.fill('CV Apotek Melati Jaya');
  await isiKolom(hal, 'email', 'kasir@apotekmelati.example.com');
  await isiKolom(hal, 'phone', '022 5550 0417');
  await isiKolom(hal, 'website', 'https://apotekmelati.example.com');
  await klik('Tempel alamat');
  await form.locator('textarea:visible').first().fill(ALAMAT_WA);
  await klik('Urai');
  await pastikan(hal, '.o_form_view', ['Jl. Contoh Melati No. 17', 'Jawa Barat', '40114', 'perlu dicek']);
  await gulirKe(hal, kancing(hal, 'Terapkan yang dicentang'), 'end');
  await foto(hal, 'kontak/02-tempel-alamat', { tanda: [[form.locator('textarea:visible').first()], [form.getByText('perlu dicek').first(), 'kanan'], [kancing(hal, 'Terapkan yang dicentang'), 'kanan']] });
  await klik('Terapkan yang dicentang');
  await simpanForm(hal);
  await form.locator('textarea:visible').first().waitFor({ state: 'detached' }).catch(() => {});
  await gulirKe(hal, form.getByText('Pratinjau cetak').first());
  await foto(hal, 'kontak/03-alamat-jadi', { tanda: [[form.getByText('Diisi manual').first(), 'kanan'], [form.getByText('Pratinjau cetak').first(), 'kanan'], [kancing(hal, 'Tambahkan Kontak Terkait'), 'kanan']] });

  // Orang yang bisa dihubungi
  await klik('Tambahkan Kontak Terkait');
  const jendela = hal.locator('.modal');
  await jendela.locator('[name=name] input').first().fill('Rani Kusuma');
  await jendela.locator('[name=function] input').first().fill('Apoteker');
  await jendela.locator('[name=email] input').first().fill('rani@apotekmelati.example.com');
  await jendela.locator('[name=phone] input').first().fill('0812 0000 0417');
  await hal.keyboard.press('Tab');
  await tenang(hal);
  await foto(hal, 'kontak/04-kontak-terkait', { tanda: [[jendela.locator('[name=name] input').first(), 'kanan'], [diModal(hal, 'Simpan & Tutup'), 'atas']] });
  await tekanModal(hal, 'Simpan & Tutup');
  await simpanForm(hal).catch(() => {});
  await pastikan(hal, '.o_form_view', ['Rani Kusuma']);
});
