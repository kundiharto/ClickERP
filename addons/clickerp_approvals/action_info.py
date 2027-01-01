from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

REQUEST = 'clickerp.approval.request'
GATED = ['clickerp.approval.mixin', 'hcm.severance', 'clickerp.sales.report', 'clickerp.tax.vat.period', 'purchase.order', 'hr.payslip.run', 'clickerp.eco',
         'clickerp.bad.debt', 'account.batch.payment']

describe(REQUEST, 'action_confirm', 'medium', 'Mengirim permintaan ini ke penyetuju untuk diputuskan.',
         effects=['Penyetuju yang mendapat giliran menerima tugas meninjau.', 'Sesudah dikirim, hanya penyetuju yang bisa membetulkan angkanya, dan Anda dikabari.'],
         undo='Klik “Batalkan”, lalu “Kembali ke Draft”.')
describe(REQUEST, 'action_refuse', 'high', 'Menolak permintaan ini atas nama Anda.',
         effects=['Permintaannya berstatus Ditolak, tanpa menunggu penyetuju lain.', 'Pemohon diberi tahu, dan dokumen terkaitnya ikut dinyatakan ditolak.'],
         undo='“Tarik Keputusan” membuka lagi permintaan biasa; sebagian jenis penolakan harus diajukan ulang.', confirm='Ya, Tolak Permintaan')
describe('clickerp.approval.refuse', 'action_refuse', 'medium', 'Menolak permintaan dengan alasan yang dipilih atau ditulis.',
         effects=['Permintaannya berstatus Ditolak dan pemohon diberi tahu alasannya.'],
         undo='“Tarik Keputusan” membuka lagi permintaan biasa; sebagian jenis penolakan harus diajukan ulang.')
describe(REQUEST, 'action_withdraw', 'medium', 'Menarik keputusan Anda, sehingga permintaan ini kembali menunggu Anda.',
         effects=['Anda mendapat tugas meninjau lagi.'], undo='Klik “Setujui” atau “Tolak” lagi.')
describe(REQUEST, 'action_cancel', 'high', 'Membatalkan permintaan persetujuan ini.',
         effects=['Semua keputusan dan tugas meninjaunya dibatalkan.', 'Yang sudah terlanjur diterapkan dari persetujuannya tidak dibalik.'],
         undo='Permintaan biasa bisa dibuka lagi dengan “Kembali ke Draft”; yang dari dokumen diajukan ulang dari dokumennya.',
         confirm='Ya, Batalkan Permintaan')
describe(REQUEST, 'action_draft', 'medium', 'Mengembalikan permintaan ke draf supaya bisa diperbaiki.',
         effects=['Keputusan penyetuju sebelumnya dikosongkan.'], undo='Klik “Kirim” lagi.')
describe('clickerp.approval.adjust', 'action_adjust_accept', 'medium', 'Menerima perubahan dari penyetuju, sehingga pengajuan ini disetujui.',
         effects=['Yang berlaku adalah isi yang disetujui, bukan yang semula Anda minta.'],
         undo='Sesudah diterima, pengajuannya disetujui dan tidak bisa ditolak lagi dari sini. Ajukan yang baru bila perlu.')
describe('clickerp.approval.delegate', 'action_delegate', 'medium', 'Menyerahkan giliran menyetujui Anda kepada orang lain.',
         effects=['Penggantinya menerima tugas meninjau, dan tugas Anda dihapus.', 'Delegasi beserta alasannya dicatat di riwayat.'],
         undo='Hanya penggantinya yang bisa menyerahkannya kembali, lewat “Delegasikan”.')
describe('clickerp.approval.delegation', 'action_cancel', 'medium', 'Menghentikan penggantian ini.',
         effects=['Permintaan yang masih menunggu kembali ke orang yang digantikan.'],
         undo='Tidak bisa diaktifkan lagi. Buat penggantian baru.', confirm='Ya, Hentikan Penggantian')
describe(GATED, 'action_request_approval', 'medium', 'Mengajukan dokumen ini ke penyetuju sebelum bisa dilanjutkan.',
         effects=['Lampiran dokumennya ikut disalin ke permintaan.', 'Permintaan lama yang masih menunggu digantikan yang baru.'],
         undo='Klik “Batalkan” di halaman permintaannya.')


@facts(REQUEST, 'action_refuse', 'action_cancel')
def _(requests):
    env = requests.env
    lines = [env._('Diajukan oleh %s.', ', '.join(requests.request_owner_id.mapped('name')[:5]))]
    if any(request.state == 'approved' for request in requests):
        lines.append(env._('Permintaan ini sudah disetujui.'))
    return lines


@asks_when(REQUEST, 'action_refuse')
def _(requests):
    # tanpa catatan keputusan di dokumennya, jendela alasan yang terbuka dan belum ada yang berubah
    return requests._has_own_decision_note()


@asks_when(REQUEST, 'action_cancel')
def _(requests):
    return requests.state == 'approved' or bool(requests.res_model)


# ---------------------------------------------------------------------- menyetujui
AFTER = 'Selama masih menunggu penyetuju lain, klik “Tarik Keputusan”. Sesudah disetujui penuh, “Batalkan” tidak membalik yang sudah diterapkan.'

describe(REQUEST, 'action_approve', 'high', 'Menyetujui permintaan ini atas nama Anda.',
         effects=['Bila persetujuan yang dibutuhkan sudah lengkap, dokumennya dinyatakan disetujui dan bisa dilanjutkan.',
                  'Sebagian jenis permintaan langsung menerapkan perubahannya.'],
         undo=AFTER, confirm='Ya, Setujui Permintaan')
describe(REQUEST, 'action_force_approve', 'high', 'Menyetujui permintaan ini tanpa menunggu penyetuju lain.',
         effects=['Semua keputusan yang masih menunggu diisi “setuju”.', 'Persetujuan paksa dicatat beserta nama Anda.'],
         undo='“Batalkan” tidak membalik yang sudah diterapkan.', confirm='Ya, Setujui Paksa')


@facts(REQUEST, 'action_approve', 'action_force_approve')
def _(requests):
    env = requests.env
    waiting = requests.approver_ids.filtered(lambda line: line.status == 'pending').user_id - env.user
    lines = [env._('Diajukan oleh %s.', ', '.join(requests.request_owner_id.mapped('name')))]
    for request in requests:
        changes = request._adjust_diff()
        lines += [env._('%(l)s: diminta %(a)s, disetujui %(b)s.', l=c['label'], a=c['old'], b=c['new']) for c in changes if not c['private']][:6]
        if changes:
            lines.append(env._('Pemohon dikabari apa yang berubah.'))
    if waiting:
        lines.append(env._('Masih menunggu keputusan: %s.', ', '.join(waiting.mapped('name')[:5])))
    return lines


@asks_when(REQUEST, 'action_approve')
def _(requests):
    # keputusan yang belum melengkapi persetujuannya masih bisa ditarik, jadi tidak perlu ditanyakan
    given = requests.approver_ids.filtered(lambda line: line.status == 'approved')
    return len(given) + len(requests._my_lines(['pending'])) >= requests.approval_minimum
