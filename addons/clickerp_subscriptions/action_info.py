"""Penjelasan tombol langganan."""
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

S = 'sale.order'
describe(S, 'action_sub_renew', 'medium', 'Membuat penawaran perpanjangan dari langganan ini.',
         effects=['Biaya sekali bayar tidak ikut disalin.'], undo='Batalkan penawarannya bila tidak jadi.')
describe(S, 'action_sub_upsell', 'medium', 'Membuat penawaran tambahan (upsell) untuk langganan yang sedang berjalan.', undo='Batalkan penawarannya bila tidak jadi.')
describe(S, 'action_invoice_now', 'high', 'Membuat dan langsung memposting faktur periode langganan ini.',
         effects=['Tanggal tagihan berikutnya maju.', 'Bila paketnya mengatur begitu dan email pelanggan ada, faktur dikirim lewat email.',
                  'Periode yang belum dimulai ditanyakan dulu di jendela terpisah.'],
         undo='Tidak bisa dibatalkan dari sini; koreksi lewat nota kredit pada fakturnya.', confirm='Ya, Tagih Sekarang')
describe('clickerp.subscription.invoice.wizard', 'action_invoice', 'high', 'Menagih periode yang belum dimulai dengan faktur yang langsung diposting.',
         effects=['Email faktur dikirim bila paketnya mengatur begitu.'], undo='Koreksi lewat nota kredit pada fakturnya.',
         opens='Jendelanya sendiri sudah menjadi konfirmasi: periode dan jumlahnya ditampilkan.')
describe(S, 'action_sub_pause', 'medium', 'Menjeda langganan sehingga tidak ditagih.', undo='Klik “Lanjutkan”.')
describe(S, 'action_sub_resume', 'medium', 'Melanjutkan penagihan langganan yang dijeda.',
         effects=['Bila ada periode terlewat, Anda diminta memilih cara menagihnya.'], undo='Klik “Jeda” lagi.')
describe('clickerp.subscription.resume.wizard', 'action_resume', 'medium', 'Melanjutkan langganan sesuai pilihan penagihan masa jeda.',
         effects=['Masa jeda yang dipilih untuk ditagih akan ikut tertagih.'], undo='Klik “Jeda” lagi selama belum ditagih.')
describe(S, 'action_sub_reopen', 'medium', 'Membuka kembali langganan yang berhenti atau ditutup.',
         effects=['Tagihan berikutnya diatur ke hari ini.'], undo='Klik “Jeda” atau “Tutup Langganan”.')
describe(S, 'action_mark_payment_failed', 'medium', 'Menandai pembayaran gagal dan menghentikan penagihan otomatis.',
         effects=['Penjual dan petugas langganan diberi tugas.'], undo='Klik “Keluarkan dari Pengecualian”.')
describe(S, 'action_clear_exception', 'medium', 'Mengeluarkan langganan dari pengecualian sehingga penagihan otomatis jalan lagi.',
         undo='Klik “Tandai Pembayaran Gagal” lagi.')
describe('clickerp.subscription.close.wizard', 'action_close', 'medium', 'Menutup langganan sekarang atau di akhir periode, dengan alasannya.',
         undo='Langganan yang sudah tertutup bisa dibuka lewat “Buka Kembali”.')


@facts(S, 'action_invoice_now')
def _(orders):
    env = orders.env
    return [env._('%(order)s untuk %(partner)s, nilai pesanan %(total)s.', order=o.name, partner=o.partner_id.name, total=formatLang(env, o.amount_total, currency_obj=o.currency_id)) for o in orders[:3]]
