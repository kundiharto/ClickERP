from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

describe('clickerp.purchase.raise', 'action_send', 'medium', 'Meminta persetujuan untuk menaikkan nilai order yang sudah dikonfirmasi.',
         effects=['Ordernya belum berubah; penyetuju menilai nilai baru dan alasannya.'],
         undo='Klik “Batalkan” di halaman permintaannya.')
describe('clickerp.appointment.booking', 'action_confirm', 'medium', 'Menerima janji temu ini dan mengabari pemesannya lewat email.',
         effects=['Bila pemesanannya punya petugas, acaranya dibuat di kalender.', 'Email konfirmasi masuk antrean kirim.'],
         undo='“Batalkan” membatalkan janji temunya dan mengirim email pembatalan.')
describe('clickerp.helpdesk.ticket', 'action_suggest_articles', 'low', 'Mencari artikel pengetahuan yang cocok dan menuliskannya sebagai catatan di tiket.')
describe('account.move', 'action_request_approval', 'medium', 'Mengajukan dokumen ini ke penyetuju; pada tagihan yang ditahan, meminta pengecualian bayar.',
         effects=['Untuk pengecualian, penyetuju melihat alasan ketidakcocokan tagihannya.'],
         undo='Klik “Batalkan” di halaman permintaannya.', confirm='Ya, Ajukan Pengecualian')
describe('clickerp.sales.report', 'action_request_signature', 'medium', 'Menyiapkan PDF laporan untuk ditandatangani Manajer Penjualan lalu Direktur.',
         effects=['Templat tanda tangan dibuat dan dicatat di log laporan.', 'Belum ada yang dikirim sebelum Anda mengirimnya dari jendela berikutnya.'],
         undo='Tutup jendelanya; templat yang sudah dibuat tetap tersimpan.')
describe('hr.payslip.run', 'action_validate', 'high', 'Mengesahkan semua slip draf di pay run ini.',
         effects=['Tiap slip mendapat nomor; bila aturan gajinya punya akun, draf jurnal gaji dibuat.',
                  'Bila Kebijakan Penggajian diatur begitu, slipnya masuk antrean email karyawan.'],
         undo='Tiap slip bisa “Setel ke Draf”, selama belum dibayar atau dikunci dan jurnalnya belum diposting.', confirm='Ya, Validasi Semua Slip')
describe('account.batch.payment', 'action_generate_file', 'medium', 'Membuat ulang berkas bank untuk batch pembayaran keluar ini.',
         effects=['Pembuatannya dicatat di riwayat batch.', 'Berkasnya tidak dikirim ke bank oleh aplikasi.'],
         undo='Bila isinya berubah, klik “Kembali ke Draf” supaya berkas lamanya dibuang.')
describe('stock.warehouse.orderpoint', 'action_buyer_reorder', 'medium', 'Membuat draf permintaan pembelian sejumlah saran pesan.',
         effects=['Belum ada yang dikirim ke pemasok.'], undo='Klik “Batal” di draf pembeliannya.')
describe('clickerp.eco', 'action_apply', 'high', 'Memberlakukan resep baru menggantikan resep lama.',
         effects=['Bila tanggal berlakunya masih nanti, diterapkan otomatis pada tanggal itu.',
                  'Saat diterapkan, resep lama diarsipkan dan keputusan untuk order berjalan dilaksanakan.'],
         undo='Tidak bisa dibatalkan. Untuk mengoreksinya, buat perubahan resep baru.', confirm='Ya, Terapkan Perubahan')
describe('clickerp.followup.send', 'action_send', 'high', 'Mengirim surat pengingat tagihan ke email pelanggan.',
         effects=['Suratnya tercatat di riwayat pelanggan dan dihitung sebagai pengingat yang sudah dikirim.'],
         undo='Tidak bisa ditarik setelah terkirim.', opens='Jendela ini sudah menampilkan surat yang akan dikirim')


@asks_when('account.move', 'action_request_approval')
def _(moves):
    return not moves._approval_scope() and moves.sudo().match_hold


@facts('account.move', 'action_request_approval')
def _(moves):
    return [line for move in moves if not move._approval_scope() for line in (move.match_issues or '').splitlines()][:3]


@asks_when('clickerp.eco', 'action_apply')
def _(ecos):
    # selama masih ada order terdampak yang belum diputuskan, jendela keputusannya yang terbuka dulu
    return not ecos.impact_undecided


@facts('hr.payslip.run', 'action_validate')
def _(runs):
    slips = runs.slip_ids.filtered(lambda slip: slip.state == 'draft')
    return [runs.env._('%s slip draf akan disahkan.', len(slips))]
