from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

REQ = 'clickerp.sign.request'
WIZ = 'clickerp.sign.send.wizard'

describe(REQ, 'action_send', 'medium', 'Mengirim dokumen ini ke penandatangan lewat email.',
         effects=['Tiap penerima mendapat tautan tanda tangan pribadi.', 'Bila berurutan, yang dikirimi hanya giliran pertama.'],
         undo='“Batalkan” mematikan tautannya, tetapi email yang sudah terkirim tidak bisa ditarik.', check='Nama dan alamat email penandatangan.')
describe(REQ, 'action_resend', 'medium', 'Mengirim email pengingat ke penandatangan yang belum menandatangani.',
         undo='Email yang sudah terkirim tidak bisa ditarik.')
describe(REQ, 'action_cancel', 'high', 'Membatalkan permintaan tanda tangan ini.',
         effects=['Semua tautan tanda tangan yang sudah dikirim tidak berlaku lagi.'],
         undo='“Kembali ke Draf” lalu “Kirim” memulai dari awal; tanda tangan yang sudah ada dihapus.', confirm='Ya, Batalkan Permintaan')
describe(REQ, 'action_back_to_draft', 'high', 'Mengembalikan permintaan ke draf supaya bisa dikirim lagi dari awal.',
         effects=['Tanda tangan dan isian yang sudah dikumpulkan dihapus.'], undo='Tidak bisa dikembalikan. Semua orang harus menandatangani lagi.',
         confirm='Ya, Hapus Tanda Tangan Lama')
describe(WIZ, 'action_send', 'high', 'Membuat permintaan tanda tangan dan langsung mengirimnya lewat email.',
         effects=['Tiap penerima mendapat tautan tanda tangan pribadi.'], undo='Permintaannya bisa dibatalkan, tetapi email yang terkirim tidak bisa ditarik.',
         opens='Jendela ini sudah menampilkan penandatangan dan pesannya untuk diperiksa')
describe(WIZ, 'action_save_draft', 'medium', 'Menyimpan permintaan tanda tangan sebagai draf tanpa mengirimnya.', undo='Klik “Batalkan” di permintaannya.')
describe(['clickerp.documents.document', 'pi.catalog'], 'action_request_signature', 'medium',
         'Menyiapkan permintaan tanda tangan untuk dokumen ini; belum ada yang dikirim.',
         effects=['Untuk berkas PDF di Dokumen, templat tanda tangan baru dibuat.'], undo='Tutup jendelanya; templat yang sudah dibuat tetap tersimpan.')


@facts(REQ, 'action_back_to_draft', 'action_cancel')
def _(requests):
    done = requests.signer_ids.filtered(lambda signer: signer.state == 'signed')
    return [requests.env._('%s orang sudah menandatangani.', len(done))] if done else []


@asks_when(REQ, 'action_back_to_draft')
def _(requests):
    return any(signer.state == 'signed' or signer.value_ids for signer in requests.signer_ids)
