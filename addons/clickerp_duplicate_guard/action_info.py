from odoo.addons.clickerp_guide.action_info import describe

OPENS = 'Jendela ini muncul sesudah tombol konfirmasi tagihan, khusus untuk nomor tagihannya'
UNDO = 'Klik “Set ke Rancangan” pada tagihannya, selama belum dibayar atau dikunci.'

describe('clickerp.bill.number', 'action_confirm', 'high', 'Menyimpan nomor tagihan pemasok lalu membukukan tagihannya.',
         undo=UNDO, opens=OPENS)
describe('clickerp.bill.number', 'action_confirm_without', 'high', 'Membukukan tagihan tanpa nomor dari pemasok.',
         effects=['Di riwayatnya dicatat bahwa tagihan dikonfirmasi tanpa nomor.'], undo=UNDO, opens=OPENS)
