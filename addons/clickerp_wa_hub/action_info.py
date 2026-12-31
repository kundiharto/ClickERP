from odoo.addons.clickerp_guide.action_info import describe

LINES = ['clickerp.wa.dispatch.log', 'clickerp.wa.history.line']

describe('clickerp.wa.composer', 'action_send', 'high', 'Mengirim pesan WhatsApp ini, atau mencatatnya saja bila masih uji coba.',
         effects=['Pesan masuk antrean kirim; di luar jam kerja bisa dijadwalkan dulu.'],
         undo='Hanya pesan yang masih antre yang bisa dibatalkan dari riwayat WhatsApp.',
         opens='Jendela ini sudah menampilkan penerima dan isi pesannya untuk diperiksa')
describe('clickerp.wa.outbox.event', 'action_retry', 'medium', 'Memasukkan lagi kiriman yang gagal ke antrean WhatsApp.',
         effects=['Pesannya dicoba kirim lagi dengan penanda yang sama, supaya tidak terkirim dua kali.'],
         undo='Tidak bisa ditarik setelah terkirim.')
describe('clickerp.wa.webhook.event', 'action_retry', 'low', 'Memproses ulang kabar masuk yang gagal diolah.')
describe(LINES, 'action_cancel', 'medium', 'Membatalkan pesan yang belum terkirim.',
         undo='Tidak bisa dilanjutkan. Buat kiriman baru bila masih diperlukan.', confirm='Ya, Batalkan Pesan')
describe('clickerp.wa.history.candidate', 'action_choose', 'medium', 'Memilih kontak yang benar supaya pesan yang tertahan bisa dikirim.',
         effects=['Pilihan ini diingat untuk nomor tersebut, dan pesannya masuk antrean kirim.'],
         undo='Selama masih antre, pesannya bisa dibatalkan.')
describe('clickerp.wa.forget.log', 'action_confirm', 'medium', 'Menyembunyikan pesan ini dari riwayat dengan alasan yang ditulis.',
         effects=['Nama Anda, waktu, dan alasannya disimpan.'], undo='Tidak ada tombol untuk memunculkannya lagi.')
describe('clickerp.wa.inbox.permission', 'action_revoke', 'medium', 'Mengakhiri izin ini sekarang juga.',
         undo='Buat izin baru bila masih diperlukan.', confirm='Ya, Akhiri Izin')
describe('res.partner', 'action_wa_stop', 'high', 'Mencatat bahwa nomor kontak ini tidak mau dikirimi promosi WhatsApp.',
         effects=['Promosi WhatsApp ke nomor ini diblokir, dan permintaannya dicatat di riwayat kontak.'],
         undo='Hanya pengelola WhatsApp yang bisa mencabutnya.', confirm='Ya, Catat Berhenti')
describe('clickerp.wa.model.binding', 'action_scan_modules', 'low', 'Mendaftarkan jenis dokumen dari aplikasi terpasang ke menu Kirim WhatsApp.')
describe(['clickerp.wa.inbox', 'clickerp.wa.user.mapping'], 'clickerp_wa_hub.action_wa_sync', 'low',
         'Mengambil daftar pengguna dan nomor terbaru dari OmniCRM.')
describe('clickerp.wa.inbox', 'action_default_scope', 'medium', 'Mengganti cakupan nomor ini dengan bawaan untuk jenisnya.',
         undo='Atur lagi cakupannya secara manual.', confirm='Ya, Kembalikan Cakupan')
describe('clickerp.wa.user.mapping', 'action_verify', 'medium', 'Menyatakan pasangan pengguna ini benar dan mengaktifkannya.',
         undo='Matikan pilihan aktif pada pasangannya.', check='Penggunanya memang pemilik akun yang dipasangkan.')
