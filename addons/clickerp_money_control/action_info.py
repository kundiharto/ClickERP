"""Penjelasan tombol Uang Masuk & Pengembalian."""
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

CASE = 'clickerp.fund.case'
REQ = 'clickerp.refund.request'
CONTACT = 'clickerp.refund.contact'
EVIDENCE = 'clickerp.refund.evidence'
UNDO_MATCH = 'Di Rekonsiliasi, klik “Batalkan” pada mutasinya.'

# ------------------------------------------------------------------ kasus dana masuk
describe(CASE, 'action_collect', 'medium', 'Membuka kasus untuk uang masuk yang belum cocok, tanpa menunggu jadwal pagi.',
         effects=['Paling banyak 100 mutasi sekali klik, masing-masing diberi penanggung jawab bawaan dan tenggat.'],
         undo='Kasus yang sudah dibuat tidak bisa dihapus; kasusnya selesai setelah uangnya dibukukan.')
describe(CASE, 'action_investigate', 'medium', 'Menandai kasus sedang diselidiki dan menjadwalkan tugas untuk penanggung jawabnya.',
         effects=['Kasus tanpa penanggung jawab menjadi milik Anda.', 'Pada kasus yang disengketakan, sengketanya dinyatakan selesai.'],
         undo='Penanggung jawab dan tenggatnya bisa diubah langsung di kasusnya.')
describe(CASE, 'action_match_best', 'high', 'Membukukan uang masuk ini ke dokumen kandidat terbaiknya.',
         effects=['Pelanggannya dicatat sebagai pemilik uang.', 'Kelebihan bayar menjadi kredit pelanggan; potongan yang dikenali dibukukan sesuai saran.'],
         undo=UNDO_MATCH, check='Kandidat dan nominalnya memang benar.', confirm='Ya, Cocokkan Uang')
describe(CASE, 'action_park', 'high', 'Memindahkan uang tanpa pemilik dari akun penampung ke akun dana belum teridentifikasi.',
         effects=['Jurnalnya langsung dibukukan.', 'Kasusnya tetap terbuka.'],
         undo=UNDO_MATCH, confirm='Ya, Pindahkan Dana')


@facts(CASE, 'action_match_best')
def _(case):
    best = next(iter(case.statement_line_id._money_candidates()), None)
    if not best:
        return []
    env = case.env
    return [env._('Uang masuk %(amount)s dicocokkan ke %(name)s (%(partner)s).', amount=formatLang(env, case.amount, currency_obj=case.currency_id),
                  name=best['name'], partner=best['partner'].name or '-')]


@facts(CASE, 'action_park')
def _(cases):
    env = cases.env
    totals = [formatLang(env, sum(part.mapped('open_amount')), currency_obj=currency) for currency, part in cases.grouped('currency_id').items()]
    return [env._('%(count)s kasus, senilai %(total)s.', count=len(cases), total=', '.join(totals))]


describe('clickerp.fund.owner', 'action_confirm', 'high', 'Menyimpan pemilik uang ini beserta buktinya, lalu memperlakukan uangnya sesuai pilihan.',
         effects=['Pilihan kredit atau titipan langsung membukukan jurnalnya.', 'Pilihan “Catat pemiliknya saja” tidak membukukan apa pun.'],
         undo='Klik “Batalkan Pemilik”; bila sudah dibukukan, batalkan dulu pencocokannya di Rekonsiliasi.',
         opens='Jendela isiannya sudah menampilkan jumlah, pemilik, dan perlakuan uangnya.')
describe('clickerp.fund.note', 'action_confirm', 'high', 'Menyimpan pertanyaan, sengketa, pembatalan pemilik, atau pengembalian lewat bank pada kasus ini.',
         effects=['Pertanyaan menjadi tugas orang yang ditanya.', 'Pengembalian lewat bank memindahkan uangnya ke akun dana belum teridentifikasi.'],
         undo='Sengketa ditutup lewat “Sengketa Selesai”; pemindahan uang dibatalkan di Rekonsiliasi.',
         opens='Jendela isiannya sudah menjadi kesempatan memeriksa.')
describe('clickerp.fund.answer', 'action_known', 'medium', 'Menjawab bahwa uang ini milik pelanggan yang Anda pilih.',
         effects=['Penanggung jawab kasus dikabari.', 'Belum ada yang dibukukan; Keuangan yang memutuskan.'],
         undo='Jawabannya tidak bisa diubah sendiri; Keuangan bisa menanyakan lagi.')
describe('clickerp.fund.answer', 'action_unknown', 'medium', 'Menjawab bahwa Anda tidak mengenali uang ini.',
         effects=['Penanggung jawab kasus dikabari.'], undo='Jawabannya tidak bisa diubah sendiri; Keuangan bisa menanyakan lagi.')
describe('clickerp.money.setup', 'action_save', 'medium', 'Menyimpan pengaturan uang masuk dan pengembalian untuk perusahaan ini.',
         effects=['Perubahannya tercatat di jejak kejadian.', 'Pilihan portal menentukan apakah pelanggan undangan bisa mengajukan.'],
         undo='Ubah nilainya lagi, lalu klik “Simpan Pengaturan”.')

# ------------------------------------------------------------------ pengajuan pengembalian
describe(REQ, 'action_request_approval', 'medium', 'Mengirim pengajuan ke penyetuju dan memesan uangnya supaya tidak terpakai di tempat lain.',
         effects=['Penyetujunya ditentukan oleh Aturan Persetujuan.'], undo='Klik “Tarik Kembali” selama belum dibayar.')
describe(REQ, 'action_withdraw_approval', 'medium', 'Menarik pengajuan kembali ke tahap tinjauan Keuangan.',
         effects=['Persetujuan yang sudah ada gugur dan harus diminta lagi dari awal.', 'Uang yang dipesan dilepas.'],
         undo='Klik “Minta Persetujuan” lagi.', confirm='Ya, Tarik Persetujuan')
describe(REQ, 'action_pay', 'high', 'Memulai pembayaran pengembalian dan mengunci pengajuannya atas nama Anda.',
         effects=['Nomor rekening tujuan ditampilkan dan pembukaannya dicatat.', 'Pembayaran baru dibukukan setelah Anda mengonfirmasinya.'],
         undo='Bila transfernya tidak jadi, klik “Pembayaran Gagal”.',
         opens='Membuka jendela berisi tujuan dan jumlahnya; belum ada yang dibukukan.')
describe(REQ, 'action_show_account', 'low', 'Menampilkan nomor rekening tujuan pelanggan; setiap pembukaan dicatat.')

describe('clickerp.refund.confirm', 'action_confirm', 'high', 'Mencatat transfer yang sudah Anda kirim beserta referensi dan buktinya.',
         effects=['Bila belum dibukukan, pembayaran keluar diposting dan melunasi sumber uangnya.', 'Pengajuannya menjadi Dibayar.',
                  'Pelanggan yang punya alamat portal dikabari lewat email.'],
         undo='Manajer Keuangan bisa klik “Pembayaran Gagal” selama uangnya belum terlihat keluar di mutasi bank.',
         check='Transfernya benar-benar sudah dikirim.', opens='Jendela pembayaran ini sudah menampilkan tujuan dan meminta bukti transfer.')
describe('clickerp.refund.confirm', 'action_bank_file', 'high', 'Membukukan pembayaran sekarang supaya bisa dimasukkan ke berkas bank.',
         effects=['Pembayaran keluar diposting bertanggal hari ini.', 'Pengajuan tetap menunggu konfirmasi setelah bank memprosesnya.'],
         undo='Manajer Keuangan bisa klik “Pembayaran Gagal” selama uangnya belum terlihat keluar di mutasi bank.',
         confirm='Ya, Bukukan Pembayaran')


@facts('clickerp.refund.confirm', 'action_bank_file')
def _(wizard):
    env = wizard.env
    return [env._('%(name)s · %(partner)s · %(amount)s', name=request.name, partner=request.partner_id.name,
                  amount=formatLang(env, request.approved_amount, currency_obj=request.currency_id))
            for request in wizard.disbursement_ids.request_id[:3]]


describe('clickerp.refund.fail', 'action_confirm', 'high', 'Menyatakan pembayaran ini gagal supaya bisa dibayar ulang.',
         effects=['Pembayaran yang sudah dibukukan dibatalkan.', 'Pengajuan kembali Disetujui, atau ditinjau ulang bila uangnya tidak tersedia lagi.'],
         undo='Tidak bisa dibatalkan; bayar lagi lewat “Bayar”.', check='Sudah dipastikan ke bank bahwa uangnya tidak keluar.',
         opens='Jendela ini meminta sebabnya dan sudah menjadi kesempatan memeriksa.')
describe('clickerp.refund.reply', 'action_confirm', 'high', 'Mengirim pesan ke pelanggan, meminta kelengkapan, atau menolak pengajuannya.',
         effects=['Pelanggan yang punya alamat portal menerima pesannya lewat email.', 'Penolakan menutup pengajuan.'],
         undo='Pesan yang terkirim tidak bisa ditarik; pengajuan yang ditolak harus diajukan baru.',
         opens='Jendela tempat menulis pesannya sudah menjadi kesempatan memeriksa.')
describe('clickerp.refund.invite', 'action_confirm', 'high', 'Mendaftarkan email orang ini untuk mengajukan pengembalian lewat portal.',
         effects=['Bila belum punya akun portal, akunnya dibuat dan undangan dikirim ke emailnya.',
                  'Alamat baru pengganti alamat lama menunggu dibenarkan rekan Keuangan lain.'],
         undo='Cabut alamatnya lewat “Cabut” di Kontak Portal.',
         opens='Jendela ini menampilkan orang dan emailnya sebelum diundang.')
describe('clickerp.refund.link', 'action_confirm', 'medium', 'Menghubungkan pengajuan dengan uang masuk di mutasi bank.',
         effects=['Bila mutasinya belum punya kasus dana masuk, kasusnya dibuat.'],
         undo='Hubungannya tidak bisa dilepas; bila keliru, tolak pengajuannya lewat “Tolak”.')
describe('clickerp.refund.new', 'action_confirm', 'medium', 'Membuat dan mengajukan pengembalian atas nama pelanggan yang tidak memakai portal.',
         effects=['Pelanggannya harus dipastikan rekan lain sebelum bisa ditinjau.'], undo='Klik “Tolak” di pengajuannya.')
describe('clickerp.refund.manual', 'action_confirm', 'medium', 'Mencatat bahwa Anda sudah memastikan pelanggannya, beserta caranya.',
         effects=['Bila berkasnya sudah lengkap, pengajuan maju ke tahap tinjauan.'],
         undo='Catatannya tidak bisa dihapus; bila keliru, tolak pengajuannya lewat “Tolak”.')
describe('clickerp.refund.upload', 'action_confirm', 'medium', 'Menyimpan berkas pendukung ke pengajuan ini.',
         undo='Berkas yang keliru bisa ditandai “Tolak”, lalu unggah yang benar.')
describe('clickerp.refund.approvers', 'action_confirm', 'medium', 'Mengganti daftar penyetuju untuk aturan pengembalian ini.',
         undo='Buka “Isi Penyetuju” lagi dan ubah daftarnya.')

# ------------------------------------------------------------------ alamat portal dan berkas
describe(CONTACT, 'action_confirm', 'medium', 'Membenarkan alamat email baru pelanggan sebagai penerima kode verifikasi.',
         effects=['Kode berikutnya dikirim ke alamat baru.', 'Alamat lama tidak berlaku lagi.'],
         undo='Klik “Cabut” bila ternyata keliru.', check='Pelanggannya sudah Anda telepon di nomor lama.', confirm='Ya, Benarkan Alamat')
describe(CONTACT, 'action_revoke', 'medium', 'Mencabut alamat ini supaya tidak bisa menerima kode lagi.',
         effects=['Kode yang masih beredar gugur.'],
         undo='Undang lagi lewat “Undang Pelanggan”; alamatnya menunggu dibenarkan rekan lain.', confirm='Ya, Cabut Alamat')
describe(EVIDENCE, 'action_open', 'low', 'Mengunduh berkas pelanggan; setiap pembukaan dicatat.')
describe(EVIDENCE, 'action_accept', 'medium', 'Menyatakan berkas ini sah; untuk bukti rekening, rekening tujuannya ikut dibenarkan.',
         effects=['Bila semua berkas sudah beres, pengajuan maju ke tahap tinjauan.'],
         undo='Penilaiannya tidak bisa diubah; bila keliru, tolak pengajuannya lewat “Tolak”.')
describe(EVIDENCE, 'action_refuse', 'medium', 'Menyatakan berkas ini tidak bisa dipakai.',
         undo='Penilaiannya tidak bisa diubah; minta berkas baru.')
