"""Penjelasan tombol pencocokan pembelian."""
from odoo.addons.clickerp_guide.action_info import describe

describe('account.move.line', 'action_vendor_dp_deduct', 'medium', 'Menambahkan baris potongan uang muka ke tagihan draf ini.',
         undo='Hapus baris potongannya selama tagihan masih draf.')
describe('clickerp.over.receipt', 'action_take_ordered', 'high', 'Menerima barang sebanyak yang dipesan saja, lalu melanjutkan validasi.',
         effects=['Kelebihannya tidak masuk stok dan tidak ditagihkan.', 'Kelebihannya dicatat di order pembeliannya.'],
         undo='Penerimaan yang sudah divalidasi dikoreksi lewat retur.', opens='Jendela ini menampilkan jumlah dipesan dan yang datang.')
describe('clickerp.over.receipt', 'action_take_all', 'high', 'Menerima seluruh barang yang datang, termasuk kelebihannya, lalu melanjutkan validasi.',
         effects=['Alasannya dicatat untuk dibaca bagian Pembelian.'],
         undo='Penerimaan yang sudah divalidasi dikoreksi lewat retur.', opens='Jendela ini menampilkan kelebihannya dan meminta alasan.')
