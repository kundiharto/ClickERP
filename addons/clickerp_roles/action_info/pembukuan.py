"""Penjelasan tindakan pembukuan: faktur, tagihan, jurnal, pembayaran, dan pengaturannya."""
from odoo.tools import format_amount, format_date

from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

from .penjualan import names, total

# jenis dokumen: apa yang berubah pada piutang atau utang
SIDES = {
    'out_invoice': 'receivable', 'out_receipt': 'receivable', 'out_refund': 'receivable_less',
    'in_invoice': 'payable', 'in_receipt': 'payable', 'in_refund': 'payable_less',
}
OPEN = 'Jendela isian dengan pilihannya sendiri.'


def booked_date(move):
    """Tanggal jurnalnya nanti. Bila tanggalnya jatuh di masa yang sudah dikunci, intinya menggesernya; (tanggal, digeser)."""
    taxed = move._affect_tax_report()
    locks = move._get_violated_lock_dates(move.date, taxed)
    return (move._get_accounting_date(move._get_accounting_date_source(), taxed, lock_dates=locks), True) if locks else (move.date, False)


# ---------------------------------------------------------------------- faktur, tagihan, jurnal
describe('account.move', 'action_post', 'high', 'Merekam dokumen ini ke pembukuan sebagai jurnal resmi.',
         effects=['Barisnya masuk ke laporan keuangan.', 'Dokumennya tidak terkirim sendiri ke pelanggan atau pemasok.', 'Bila nilainya perlu persetujuan, ditolak sampai disetujui.'],
         undo='Klik “Reset ke Draft” selama tanggalnya belum dikunci. Bila sudah diterima pelanggan, buat “Nota Kredit”.',
         check='Tanggal, mitra, akun, pajak, dan jumlahnya.', confirm='Ya, Rekam ke Pembukuan')


@facts('account.move', 'action_post')
def _(moves):
    env, moves = moves.env, moves.filtered(lambda move: move.state == 'draft' and move.line_ids)
    if not moves:
        return []
    label = {
        'receivable': env._('Piutang dari %(partner)s bertambah %(total)s.'), 'receivable_less': env._('Piutang dari %(partner)s berkurang %(total)s.'),
        'payable': env._('Utang ke %(partner)s bertambah %(total)s.'), 'payable_less': env._('Utang ke %(partner)s berkurang %(total)s.'),
    }
    lines = [label[side] % {'partner': names(chosen.partner_id) or '-', 'total': total(chosen)}
             for side, chosen in moves.grouped(lambda move: SIDES.get(move.move_type)).items() if side]
    entries = moves.filtered(lambda move: move.move_type == 'entry')
    for currency, chosen in entries.grouped('company_currency_id').items():
        lines.append(env._('%(count)s jurnal, jumlah debitnya %(total)s.', count=len(chosen), total=format_amount(env, sum(chosen.line_ids.mapped('debit')), currency)))
    dates = [booked_date(move) for move in moves[:200]]
    first, last = min(date for date, _moved in dates), max(date for date, _moved in dates)
    lines.append(env._('Tanggal jurnalnya %s.', format_date(env, first)) if first == last else env._('Tanggal jurnalnya %(first)s sampai %(last)s.', first=format_date(env, first), last=format_date(env, last)))
    if any(shifted for _date, shifted in dates):
        lines.append(env._('Tanggal semula sudah dikunci, jadi jurnalnya digeser.'))
    return lines


describe('account.move', 'button_draft', 'medium', 'Mengeluarkan dokumen dari pembukuan sementara supaya bisa diperbaiki.',
         effects=['Selama draf, dokumen ini tidak dihitung di laporan keuangan.', 'Bukti potong dan jadwal penangguhan yang masih draf untuk dokumen ini ikut dibatalkan atau dihapus.'],
         undo='Klik “Rekam” atau “Konfirmasi” lagi setelah diperbaiki.', check='Periode yang sudah dikunci dan dokumen yang sudah dikunci tidak bisa dikembalikan ke draf.')
describe('account.move', 'button_cancel', 'high', 'Membatalkan dokumen ini. Nomor dan isinya tetap tersimpan, tetapi tidak dihitung.',
         effects=['Bila ini jurnal sebuah pembayaran, pembayarannya ikut dibatalkan.', 'Pasangannya dengan pembayaran atau dokumen lain dilepas.'], undo='Klik “Reset ke Draft”. Tagihan barang titipan harus dibuat baru.', confirm='Ya, Batalkan Dokumen')


@asks_when('account.move', 'button_cancel')
def _(moves):
    """Draf biasa tidak ditanyakan. Yang pernah direkam, punya pembayaran, atau berisi barang titipan ditanyakan."""
    return moves.filtered(lambda move: move.posted_before or move.payment_ids) or hasattr(moves, '_consign_own') and moves._consign_own()


describe('account.move', 'button_hash', 'critical', 'Mengunci dokumen untuk seterusnya, sehingga isinya tidak bisa diubah lagi.',
         effects=['Dokumen sebelumnya dalam urutan nomor yang sama ikut dikunci.', 'Penguncian ini ditulis di riwayatnya.'],
         undo='Tidak bisa dibatalkan. Kesalahan hanya bisa dikoreksi lewat nota kredit atau jurnal balik.', check='Semua dokumen di urutan nomor itu sudah benar.', confirm='Ya, Kunci Dokumen')
describe('account.move', 'action_delete_duplicates', 'critical', 'Menghapus dokumen lain yang tampak sama dengan dokumen ini.',
         effects=['Dokumen yang sedang dibuka tidak dihapus.', 'Lampiran di dokumen kembarannya ikut terhapus.'], undo='Tidak bisa dikembalikan dari aplikasi.',
         check='Buka dulu kembarannya, pastikan memang tagihan yang sama.', confirm='Ya, Hapus Dokumen Kembar')


@facts('account.move', 'action_delete_duplicates')
def _(moves):
    env, twins = moves.env, moves.duplicated_ref_ids
    done = twins.filtered(lambda move: move.state == 'posted')
    return [
        env._('Yang dihapus: %(names)s, nilainya %(total)s.', names=', '.join(twins[:5].mapped('display_name')), total=total(twins)) if twins else None,
        env._('%s di antaranya sudah direkam ke pembukuan.', len(done)) if done else None,
    ]


describe('account.move', 'action_reload_imported_data', 'high', 'Mengisi ulang dokumen dari berkas aslinya.',
         effects=['Baris, tanggal, mitra, dan nomor yang sekarang dikosongkan dulu, termasuk yang Anda ubah sendiri.'], undo='Tidak bisa dibatalkan. Isian yang hilang harus diketik lagi.',
         confirm='Ya, Isi Ulang dari Berkas')
describe('account.move', 'action_update_fpos_values', 'medium', 'Menghitung ulang pajak dan akun tiap baris menurut posisi fiskal yang dipilih.',
         effects=['Pajak dan akun yang diubah sendiri di baris ikut tertimpa.'], undo='Pilih posisi fiskal semula, lalu klik lagi, atau ubah barisnya.')
describe('account.move', 'refresh_invoice_currency_rate', 'medium', 'Mengganti kurs dokumen dengan kurs yang berlaku pada tanggalnya.', undo='Ketik lagi kurs yang diinginkan.')
describe('account.move', 'action_activate_currency', 'medium', 'Mengaktifkan mata uang dokumen ini supaya bisa dipakai.', undo='Nonaktifkan lagi di pengaturan Mata Uang.')
describe('account.move.reversal', 'refund_moves', 'high', 'Membuat dokumen pembalik: nota kredit untuk faktur, atau jurnal balik untuk jurnal.',
         effects=['Nota kredit dibuat sebagai draf dan perlu dikonfirmasi.', 'Jurnal balik langsung direkam, kecuali tanggalnya masih nanti.'],
         undo='Nota kredit draf bisa dihapus. Jurnal balik dikembalikan dengan “Reset ke Draft”.', check='Tanggal dan alasannya.', opens=OPEN)
describe('account.move.reversal', 'modify_moves', 'high', 'Menutup faktur ini dengan nota kredit, lalu membuat faktur draf baru untuk diperbaiki.',
         effects=['Nota kreditnya langsung direkam dan dipasangkan dengan faktur lama.', 'Faktur baru belum masuk pembukuan sampai dikonfirmasi.'],
         undo='Nota kreditnya bisa dikembalikan dengan “Reset ke Draft”, dan faktur barunya dihapus.', opens=OPEN)
describe('validate.account.move', 'validate_move', 'high', 'Merekam semua dokumen yang dipilih ke pembukuan.',
         effects=['Yang tanggalnya masih nanti direkam otomatis pada tanggalnya, kecuali Anda memilih merekam sekarang.', 'Peringatan yang dicentang untuk diabaikan tidak muncul lagi bagi mitra itu.'],
         undo='Klik “Reset ke Draft” di tiap dokumen selama tanggalnya belum dikunci.', opens='Jendela konfirmasi yang menyebut peringatannya.')
describe('account.journal', 'action_post_all_entries', 'high', 'Merekam semua dokumen draf di jurnal ini sekaligus.',
         effects=['Yang perlu diperiksa dulu, misalnya bertanggal nanti, ditanyakan dalam jendela tersendiri. Lainnya langsung direkam.'],
         undo='Klik “Reset ke Draft” di tiap dokumen selama tanggalnya belum dikunci.', check='Semua draf di jurnal ini memang sudah selesai diisi.', confirm='Ya, Rekam Semua Draf')


@facts('account.journal', 'action_post_all_entries')
def _(journals):
    env = journals.env
    moves = env['account.move'].search([('journal_id', 'in', journals.ids), ('state', '=', 'draft')]).filtered('line_ids')
    if not moves:
        return [env._('Tidak ada draf yang bisa direkam.')]
    return [env._('%(count)s draf di %(journal)s, bertanggal %(first)s sampai %(last)s.', count=len(moves), journal=names(journals),
                  first=format_date(env, min(moves.mapped('date'))), last=format_date(env, max(moves.mapped('date'))))]


# ---------------------------------------------------------------------- mengirim faktur
describe('account.move.send.wizard', 'action_send_and_print', 'high', 'Membuat PDF fakturnya, lalu mengirimnya lewat cara yang dicentang.',
         effects=['Pilihan cara kirimnya diingat untuk pelanggan ini.', 'Bila tidak ada email yang dicentang, berkasnya hanya dibuat atau diunduh.'],
         undo='Email yang sudah terkirim tidak bisa ditarik. Kirim lagi yang benar.', check='Alamat email dan lampirannya.', opens='Jendela kirim yang menampilkan penerima dan isi pesannya.')
describe('account.move.send.batch.wizard', 'action_send_and_print', 'high', 'Mengirim semua faktur yang dipilih ke pelanggannya masing-masing.',
         effects=['Pengirimannya dikerjakan di belakang layar, jadi bisa selesai beberapa saat lagi.'], undo='Tidak bisa ditarik setelah terkirim.',
         opens='Jendela kirim yang menyebut jumlah dan cara kirimnya.')

# ---------------------------------------------------------------------- pembayaran
describe('account.payment', 'action_post', 'high', 'Mencatat pembayaran ini sebagai sudah dibayar atau sudah diterima.',
         effects=['Uangnya tidak dipindahkan oleh aplikasi, kecuali pembayaran dengan kartu tersimpan yang langsung ditagih.', 'Pembayaran yang perlu persetujuan ditolak sampai disetujui.'],
         undo='Klik “Reset ke Draft” selama belum masuk berkas bank dan tanggalnya belum dikunci.', check='Penerima, rekening, jumlah, dan tanggalnya.', confirm='Ya, Konfirmasi Pembayaran')


@facts('account.payment', 'action_post')
def _(payments):
    env, payments = payments.env, payments.filtered(lambda payment: payment.state in (False, 'draft'))
    if not payments:
        return []
    lines = []
    for kind, text in (('outbound', env._('Uang keluar %(total)s kepada %(partner)s lewat %(journal)s.')), ('inbound', env._('Uang masuk %(total)s dari %(partner)s lewat %(journal)s.'))):
        chosen = payments.filtered(lambda payment, kind=kind: payment.payment_type == kind)
        if chosen:
            lines.append(text % {'total': total(chosen, 'amount'), 'partner': names(chosen.partner_id) or '-', 'journal': names(chosen.journal_id)})
    dates = sorted({format_date(env, payment.date) for payment in payments}) if len(payments) < 6 else []
    if any(payment.outstanding_account_id or payment.move_id for payment in payments):
        lines.append(env._('Jurnalnya langsung direkam, tanggal %s.', ', '.join(dates)) if dates else env._('Jurnalnya langsung direkam.'))
    else:
        lines.append(env._('Belum ada jurnal. Jurnalnya dibuat saat mutasi banknya dicocokkan.'))
    if hasattr(payments, '_approval_state') and any(payment._approval_required() and payment._approval_state() != 'approved' for payment in payments):
        lines.append(env._('Nilainya perlu persetujuan. Klik “Minta Persetujuan” dulu.'))
    return lines


describe('account.payment', 'action_validate', 'medium', 'Menandai pembayaran sudah cocok dengan rekening bank.', undo='Klik “Reset ke Draft” selama tanggalnya belum dikunci.')
describe('account.payment', 'action_draft', 'medium', 'Mengembalikan pembayaran ke draf supaya bisa diperbaiki. Jurnalnya ikut menjadi draf.',
         effects=['Selama draf, uangnya tidak dihitung di saldo jurnal.'], undo='Klik “Konfirmasi” lagi.',
         check='Pembayaran yang sudah masuk berkas bank hanya bisa dikembalikan oleh Administrator Akuntansi.')
describe('account.payment', 'action_cancel', 'high', 'Membatalkan catatan pembayaran ini.',
         effects=['Jurnal yang masih draf dihapus; jurnal yang sudah direkam dibatalkan.', 'Uang yang sudah berpindah di bank tidak kembali sendiri.'],
         undo='Klik “Reset ke Draft”, lalu konfirmasi lagi.', check='Faktur atau tagihannya kembali terhitung belum dibayar.', confirm='Ya, Batalkan Pembayaran')


@facts('account.payment', 'action_cancel')
def _(payments):
    env, bills = payments.env, payments.reconciled_invoice_ids | payments.reconciled_bill_ids
    return [env._('Nilainya %(total)s, mitranya %(partner)s.', total=total(payments, 'amount'), partner=names(payments.partner_id) or '-') if payments else None,
            env._('Yang tadinya dibayar olehnya: %s.', ', '.join(bills[:5].mapped('display_name'))) if bills else None]


@asks_when('account.payment', 'action_cancel')
def _(payments):
    """Draf yang belum pernah direkam dibatalkan tanpa ditanya."""
    return payments.filtered(lambda payment: payment.state != 'draft' or payment.move_id.posted_before)


describe('account.payment', 'action_reject', 'medium', 'Menandai pembayaran yang sudah dikirim ternyata ditolak bank.', effects=['Jurnalnya belum berubah.'],
         undo='Klik “Reset ke Draft”.', check='Untuk mengeluarkannya dari pembukuan, kembalikan ke draf atau batalkan.')
describe('account.payment', 'mark_as_sent', 'medium', 'Menandai pembayaran sudah dikirim ke bank atau diserahkan. Hanya tanda, jurnalnya tetap.', undo='Klik tombol pembatal tandanya di tempat yang sama.')
describe('account.payment', 'unmark_as_sent', 'medium', 'Menghapus tanda terkirim di pembayaran ini. Jurnalnya tetap.', undo='Klik “Tandai sebagai Terkirim”.')
describe('account.payment.register', 'action_create_payments', 'high', 'Mencatat pembayaran untuk faktur atau tagihan yang dipilih.',
         effects=['Dokumennya berkurang sisa tagihannya, atau menjadi lunas.', 'Pembayaran yang perlu persetujuan disimpan sebagai draf dan dikirim ke penyetujunya.', 'Uangnya sendiri tidak dipindahkan oleh aplikasi.'],
         undo='Buka pembayarannya, klik “Reset ke Draft”, lalu “Batal”.', check='Jumlah, jurnal bank, dan tanggal bayarnya.', opens='Jendela isian jumlah, bank, dan tanggal bayar.')
describe('payment.refund.wizard', 'action_refund', 'high', 'Mengembalikan uang pelanggan lewat penyedia pembayarannya.', effects=['Permintaannya langsung dikirim ke penyedia pembayaran.'],
         undo='Tidak bisa dibatalkan dari sini.', check='Jumlah yang dikembalikan.', opens='Jendela isian jumlah yang dikembalikan.')

# ---------------------------------------------------------------------- jurnal bantu
describe('account.accrued.orders.wizard', 'create_entries', 'high', 'Merekam jurnal biaya atau pendapatan yang belum ditagih, beserta jurnal baliknya.',
         effects=['Jurnal pertamanya langsung direkam.', 'Jurnal baliknya direkam otomatis pada tanggal balik yang dipilih.'], undo='Klik “Reset ke Draft” pada kedua jurnalnya, lalu batalkan.', opens=OPEN)
describe('account.automatic.entry.wizard', 'do_action', 'high', 'Memindahkan nilai baris jurnal yang dipilih ke periode atau akun lain.',
         effects=['Jurnal pemindahannya langsung direkam.', 'Pemindahan senilai batas persetujuan ditolak dan harus dibuat sebagai entri jurnal.'],
         undo='Klik “Reset ke Draft” di jurnal yang dibuatnya, lalu batalkan.', opens='Jendela isian yang menampilkan pratinjau jurnalnya.')
describe('account.resequence.wizard', 'resequence', 'high', 'Memberi nomor baru pada semua dokumen yang dipilih.',
         effects=['Nomor lama diganti. Dokumen yang sudah diterima pelanggan atau pemasok tetap memakai nomor lamanya.'],
         undo='Tidak ada tombol pembatal. Jalankan lagi dengan nomor awal yang lama.', opens='Jendela yang menampilkan nomor lama dan nomor barunya.')
describe('account.secure.entries.wizard', 'action_secure_entries', 'critical', 'Mengunci semua jurnal sampai tanggal yang dipilih, untuk seterusnya.',
         effects=['Jurnal yang dikunci tidak bisa diubah atau dikembalikan ke draf.'], undo='Tidak bisa dibatalkan. Kesalahan hanya bisa dikoreksi lewat jurnal balik.',
         check='Semua jurnal sampai tanggal itu sudah benar.', opens='Jendela isian tanggal yang menyebut peringatannya.')
describe('account.merge.wizard', 'action_merge', 'critical', 'Menggabungkan akun yang dicentang. Semua jurnalnya dipindahkan ke akun pertama.',
         effects=['Akun lainnya dihapus setelah isinya dipindahkan.'], undo='Tidak bisa dibatalkan.', check='Akun yang digabung memang berarti sama.', opens='Jendela yang menampilkan akun yang akan digabung.')
describe('account.reconcile.model', 'action_set_manual', 'medium', 'Menjadikan aturan ini hanya saran. Mutasi bank tidak lagi dicocokkan otomatis olehnya.', undo='Klik “Otomatiskan”.')
describe('account.reconcile.model', 'action_set_auto_reconcile', 'medium', 'Menjalankan aturan ini otomatis pada mutasi bank yang cocok, tanpa menunggu Anda.', undo='Klik “Tetapkan Manual”.',
         check='Aturannya sudah tepat, karena jurnalnya terbentuk tanpa diperiksa.')

# ---------------------------------------------------------------------- posting otomatis tagihan pemasok
describe('account.autopost.bills.wizard', 'action_automate_partner', 'medium', 'Mulai sekarang tagihan pemasok ini yang diisi dari berkas langsung direkam tanpa diperiksa.',
         undo='Ubah pilihan rekam otomatisnya di kontak pemasok, bagian pembukuan.')
describe('account.autopost.bills.wizard', 'action_ask_later', 'medium', 'Tetap memeriksa tagihan pemasok ini sendiri, dan ditanya lagi lain kali.', undo='Ubah pilihan rekam otomatisnya di kontak pemasok, bagian pembukuan.')
describe('account.autopost.bills.wizard', 'action_never_automate_partner', 'medium', 'Selalu memeriksa tagihan pemasok ini sendiri, dan tidak ditanya lagi.', undo='Ubah pilihan rekam otomatisnya di kontak pemasok, bagian pembukuan.')

# ---------------------------------------------------------------------- pengaturan
describe('account.financial.year.op', 'action_save_onboarding_fiscal_year', 'medium', 'Menyimpan awal pembukuan dan akhir tahun buku perusahaan.', undo='Ubah lagi di pengaturan pembukuan.')
describe('account.fiscal.position', 'action_create_foreign_taxes', 'high', 'Membuat pajak dan akun untuk negara di posisi fiskal ini.',
         effects=['Modul pajak negara itu dipasang bila belum ada.'], undo='Tidak ada tombol pembatal. Pajak yang belum dipakai bisa diarsipkan.', confirm='Ya, Buat Pajak Negara Itu')
describe('res.config.settings', 'reload_template', 'critical', 'Memuat ulang bagan akun bawaan ke perusahaan ini.',
         effects=['Akun, pajak, dan jurnal bawaan yang belum ada ditambahkan.', 'Pajak bawaan yang pernah diubah bisa digantikan versi bawaannya.'],
         undo='Tidak bisa dibatalkan. Perubahannya harus dikembalikan satu per satu.', check='Lakukan di luar jam kerja, dan cadangkan data lebih dulu.', confirm='Ya, Muat Ulang Bagan Akun')
describe('res.config.settings', 'action_eu_oss_tax_mapping', 'high', 'Memasang aturan pajak penjualan antarnegara Uni Eropa untuk perusahaan ini.',
         effects=['Modulnya dipasang bila belum ada, lalu pajaknya dipetakan.'], undo='Tidak ada tombol pembatal. Pajak yang belum dipakai bisa diarsipkan.', check='Perusahaan di Indonesia tidak memerlukannya.',
         confirm='Ya, Pasang Pajak Uni Eropa')
describe('base.document.layout', 'document_layout_save', 'medium', 'Menyimpan tampilan dokumen: logo, warna, dan susunannya, untuk semua cetakan perusahaan.', undo='Buka lagi tata letak dokumen dan ubah.')
describe('base.document.layout', 'action_configure_later', 'medium', 'Melanjutkan mencetak dengan tampilan bawaan. Susunan yang pernah dipilih dilepas.', undo='Pilih lagi susunannya di pengaturan tata letak dokumen.')
