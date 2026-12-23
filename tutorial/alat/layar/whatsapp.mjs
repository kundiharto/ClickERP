// Bab "WhatsApp": Dimas menyiapkan pesan penawaran (mode Uji Coba, tidak ada yang terkirim), lalu Ratna melihat log dan mode kirim. Mulai dari "awal" (data 52).
import { alur, pastikan, tenang } from './pustaka.mjs';
import { diModal, foto, kancing, menuLagi, sebagai, sepi, tekan, tekanModal } from './bantu-jual.mjs';

const isi = async (hal, apa) => console.log(apa, (await hal.locator(apa === 'MODAL' ? '.modal' : '.o_action_manager').innerText()).replace(/\s*\n+\s*/g, ' | ').slice(0, 1500));

await alur(async (hal) => {
  await sebagai(hal, 'dimas', 'Penjualan');
  await hal.getByText('S00002').first().click();
  await hal.waitForSelector('.o_form_view');
  await tenang(hal);
  await tekan(hal, 'Kirim WA');
  const jendela = hal.locator('.modal');
  await jendela.locator('[name=inbox_id]').first().waitFor();
  await tenang(hal);
  await isi(hal, 'MODAL');
  await pastikan(hal, '.modal', 'Mode Uji Coba');
  await foto(hal, 'whatsapp/01-tulis', { tanda: [[jendela.locator('div[name=inbox_id]').first(), 'atas'], [jendela.locator('div[name=template_id]').first(), 'atas'], [jendela.locator('[name=body]').first(), 'kanan'], [diModal(hal, 'Catat Uji Coba'), 'kanan']] });
  await tekanModal(hal, 'Catat Uji Coba');
  await sepi(hal);
  const lencana = hal.locator('.o-form-buttonbox button', { hasText: 'WA' }).first();
  await lencana.waitFor();
  await lencana.click();
  await jendela.locator('.o_kanban_record').first().waitFor();
  await tenang(hal);
  await isi(hal, 'MODAL');
  await foto(hal, 'whatsapp/02-riwayat', { tanda: [[jendela.locator('.o_kanban_record [name=state]').first(), 'kiri']] });

  await sebagai(hal, 'ratna', 'WhatsApp');
  await menuLagi(hal, 'Log Pesan');
  await isi(hal, 'LOG');
  await foto(hal, 'whatsapp/03-log', { potong: { x: 0, y: 0, width: 1280, height: 420 } });
  await menuLagi(hal, 'Konfigurasi', 'Mode Kirim per Dokumen');
  await isi(hal, 'MODE');
  await foto(hal, 'whatsapp/04-mode', { potong: { x: 0, y: 0, width: 1280, height: 420 } });
});
