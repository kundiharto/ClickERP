"""Penjelasan tombol Konfirmasi Order."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('sale.order', 'action_order_confirm_request', 'medium', 'Meminta petugas memeriksa pesanan lalu mengirim Konfirmasi Order ke pelanggan.',
         effects=['Penawaran draf ditandai terkirim sehingga isinya terkunci.', 'Petugas Konfirmasi Order mendapat pengingat.'],
         undo='Klik “Buat Revisi” untuk mengubah isinya; permintaan konfirmasinya gugur.')
describe('sale.order', 'action_order_confirm_yes', 'high', 'Mencatat bahwa pelanggan menyetujui Konfirmasi Order.',
         effects=['Bila konfirmasi otomatis dinyalakan, pesanannya langsung dikonfirmasi.'],
         undo='Bila belum dikonfirmasi, klik “Buat Revisi” untuk menggugurkannya. Bila sudah, klik “Batal” di pesanan.',
         check='Jawaban pelanggan memang menyetujui isi yang dikirim.', confirm='Ya, Catat Persetujuan')
describe('clickerp.order.confirm.send', 'action_send', 'medium', 'Mengirim Konfirmasi Order ke pelanggan lewat jalur yang dipilih, atau mencatatnya.',
         effects=['Bila WhatsApp masih mode Uji Coba, pesan WhatsApp hanya dicatat dan tidak dikirim.'],
         undo='Pesan yang sudah terkirim tidak bisa ditarik; “Kirim Ulang Konfirmasi” mengganti kiriman lama.')
describe('clickerp.order.confirm.answer', 'action_save', 'medium', 'Menyimpan permintaan revisi pelanggan, atau melewati Konfirmasi Order dengan alasan.',
         effects=['Bila revisi: sales diingatkan.', 'Bila dilewati: pesanannya langsung dikonfirmasi.'],
         undo='Revisi: kirim ulang konfirmasinya. Pesanan yang sudah dikonfirmasi dibatalkan lewat “Batal”.')


@facts('sale.order', 'action_order_confirm_yes')
def _(orders):
    env, lines = orders.env, []
    for order in orders[:1]:
        if env['clickerp.sale.control']._for(order.company_id).confirm_auto:
            lines.append(env._('%s akan langsung dikonfirmasi.', order.name))
    return lines
