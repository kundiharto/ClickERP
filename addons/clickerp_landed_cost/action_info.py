"""Penjelasan tombol biaya impor."""
from odoo.addons.clickerp_guide.action_info import describe

describe('stock.picking', 'action_landed_cost', 'medium', 'Membuka biaya impor penerimaan ini; bila belum ada, drafnya dibuat dari perkiraan.',
         effects=['Belum ada nilai stok yang berubah.'], undo='Draf yang tidak dipakai bisa ditutup lewat “Batalkan Draf”.')
describe('stock.landed.cost', 'action_fill_estimate', 'medium', 'Mengisi baris biaya dari Analisis Biaya yang sudah disetujui.',
         effects=['Baris perkiraan harus ditautkan ke tagihan atau jurnalnya sebelum dibukukan.'], undo='Hapus barisnya selama masih draf.')
describe('stock.landed.cost', 'action_reverse', 'high', 'Membatalkan biaya impor yang sudah dibukukan dengan pembagian lawan.',
         effects=['Nilai stok dan jurnalnya dikembalikan.', 'Tagihannya bisa dibagi lagi.'],
         undo='Bagi lagi tagihannya lewat biaya impor baru.', confirm='Ya, Batalkan Pembagian')
