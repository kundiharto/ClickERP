from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

from .models.campaign import eval_domain

CAMPAIGN = 'marketing.campaign'

describe('marketing.trace', 'action_execute', 'high', 'Menjalankan langkah kampanye ini sekarang, tanpa menunggu jadwalnya.',
         effects=['Bila langkahnya berupa pesan, pesannya bisa langsung dikirim ke kontaknya.'],
         undo='Tidak bisa dibatalkan.', confirm='Ya, Jalankan Sekarang')
describe('marketing.campaign.test.wizard', 'action_launch', 'medium', 'Mendaftarkan satu kontak sebagai peserta uji kampanye.',
         effects=['Langkah uji yang dijalankan bisa benar-benar terkirim ke kontak itu.'],
         undo='Pakai kontak percobaan; pesan yang terkirim tidak bisa ditarik.')
describe('marketing.campaign.enroll.wizard', 'action_enroll', 'high', 'Mendaftarkan semua kontak yang cocok dengan saringan sebagai peserta.',
         effects=['Paling banyak 10.000 data diperiksa sekali jalan.', 'Peserta baru akan menjalani langkah kampanye, termasuk pesannya.'],
         undo='Menghentikan kampanye membatalkan langkah terjadwal; yang sudah terkirim tidak bisa ditarik.', confirm='Ya, Daftarkan Peserta')
describe('marketing.campaign.template.wizard', 'action_apply', 'high', 'Mengisi kampanye dengan langkah-langkah dari templat.',
         effects=['Bila diminta mengganti, langkah yang sudah ada dihapus.', 'Sebagian templat juga membuat program kupon atau daftar baru.'],
         undo='Langkah yang dihapus tidak bisa dikembalikan.', confirm='Ya, Ganti Langkah Kampanye')
describe('marketing.campaign.ai.wizard', 'action_generate', 'high', 'Menyusun langkah kampanye dari permintaan Anda, dibantu AI bila aktif.',
         effects=['Bila AI aktif, permintaan Anda dikirim ke penyedia AI.', 'Bila diminta mengganti, langkah yang sudah ada dihapus.'],
         undo='Langkah yang dihapus tidak bisa dikembalikan.', confirm='Ya, Ganti Langkah Kampanye')


@facts('marketing.campaign.enroll.wizard', 'action_enroll')
def _(wizards):
    env = wizards.env
    return [env._('%s data cocok dengan saringan ini.', env[wizard.model_name].search_count(eval_domain(wizard.domain, env), limit=10000))
            for wizard in wizards if wizard.model_name]


@asks_when(['marketing.campaign.template.wizard', 'marketing.campaign.ai.wizard'], 'action_apply', 'action_generate')
def _(wizards):
    return wizards.replace_existing and bool(wizards.campaign_id.activity_ids)


describe('marketing.campaign', 'action_start', 'high', 'Menjalankan kampanye dan mendaftarkan kontak yang memenuhi syaratnya.',
         effects=['Langkahnya berjalan otomatis sesuai jadwalnya, termasuk mengirim pesan.', 'Langkah yang dulu tertahan karena kampanye dihentikan dilanjutkan.'],
         undo='Klik “Hentikan” untuk menahan langkah yang masih menunggu. Pesan yang sudah terkirim tidak bisa ditarik.',
         check='Syarat peserta, isi pesan, dan jadwal langkahnya.', confirm='Ya, Mulai Kampanye')


@facts('marketing.campaign', 'action_start')
def _(campaigns):
    return [campaigns.env._('%(name)s: %(count)s langkah.', name=campaign.name, count=len(campaign.activity_ids)) for campaign in campaigns[:3]]
