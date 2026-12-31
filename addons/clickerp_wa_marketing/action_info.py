from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

CAMPAIGN = 'marketing.campaign'
IRREVOCABLE = 'Pesan yang sudah terkirim tidak bisa ditarik; “Kembali ke Uji Coba” menghentikan kiriman sungguhan.'

describe(CAMPAIGN, 'action_wa_go_live', 'high', 'Mengaktifkan kirim WhatsApp sungguhan untuk kampanye ini.',
         effects=['Promosi yang belum disetujui diajukan dulu ke Pengelola WhatsApp.',
                  'Peserta yang baru sampai uji coba dihapus supaya didaftarkan lagi saat kampanye dimulai.',
                  'Setelah kampanye dimulai, pesan dikirim ke pelanggan atas nama Anda.'],
         undo=IRREVOCABLE, check='Isi pesan dan daftar penerimanya.', confirm='Ya, Aktifkan Kirim WhatsApp')
describe(CAMPAIGN, 'action_wa_approve', 'high', 'Menyetujui promosi WhatsApp ini untuk dikirim.',
         effects=['Setelah kampanye dimulai, pesannya dikirim ke pelanggan.'], undo=IRREVOCABLE,
         check='Isi pesan dan sasaran penerimanya.', confirm='Ya, Setujui Promosi')
describe(CAMPAIGN, 'action_wa_dry_run', 'high', 'Mengembalikan WhatsApp kampanye ini ke uji coba.',
         effects=['Pesan WhatsApp yang masih antre dibatalkan.', 'Persetujuan promosinya gugur.'],
         undo='Aktifkan lagi dengan “Aktifkan Kirim WhatsApp”; pesan yang dibatalkan tidak diantrekan ulang.', confirm='Ya, Kembali ke Uji Coba')
describe(CAMPAIGN, 'action_stop', 'medium', 'Menghentikan kampanye dan membatalkan langkah yang masih terjadwal.',
         effects=['Pesan WhatsApp yang masih antre ikut dibatalkan.'],
         undo='“Mulai” menjadwalkan lagi langkahnya, tetapi pesan WhatsApp yang sudah dibatalkan tidak diantrekan ulang.')
describe('marketing.participant', 'action_reset', 'high', 'Mengulang peserta ini dari langkah pertama kampanye.',
         effects=['Riwayat langkahnya dihapus.', 'Pesan yang masih antre dibatalkan.', 'Langkah yang sudah pernah dikirim bisa terkirim lagi.'],
         undo='Tidak bisa dibatalkan.', confirm='Ya, Ulang dari Awal')
describe('clickerp.wa.auto.control', 'action_pause', 'medium', 'Menghentikan semua kiriman WhatsApp otomatis di perusahaan.', undo='Klik “Lanjutkan”.')
describe('clickerp.wa.auto.control', 'action_resume', 'high', 'Menyalakan lagi semua kiriman WhatsApp otomatis.',
         effects=['Pesan dan langkah yang tertahan dijadwalkan untuk dikirim sekarang atau pada jamnya.'],
         undo='“Hentikan Semua” menahan sisanya; yang sudah terkirim tidak bisa ditarik.', confirm='Ya, Lanjutkan Kiriman')


@facts(CAMPAIGN, 'action_wa_go_live', 'action_wa_approve')
def _(campaigns):
    count = campaigns.env['marketing.participant'].search_count([('campaign_id', 'in', campaigns.ids), ('is_test', '=', False)])
    return [campaigns.env._('%s peserta terdaftar saat ini.', count)]


@asks_when(CAMPAIGN, 'action_wa_dry_run')
def _(campaigns):
    return campaigns.wa_state != 'dry_run'
