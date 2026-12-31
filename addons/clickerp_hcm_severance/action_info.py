"""Penjelasan tombol hak akhir."""
from odoo.addons.clickerp_guide.action_info import describe

describe('hcm.severance', 'action_submit', 'medium', 'Mengajukan hitungan hak akhir ini untuk disetujui.',
         effects=['Hitungannya tidak bisa diubah selama menunggu.', 'Bila disetujui, draf tagihan untuk Keuangan dibuat.'],
         undo='Batalkan permintaan persetujuannya selama belum disetujui.')
describe('hcm.severance', 'action_recompute', 'medium', 'Membaca ulang upah, masa kerja, dan sisa cuti, lalu menghitung lagi.',
         effects=['Isian tangan selain uang pisah, ongkos pulang, dan hak lain kembali ke data.'],
         undo='Tidak ada tombol untuk kembali ke isian sebelumnya.', confirm='Ya, Hitung Ulang Hak Akhir')
describe('hcm.offboarding', 'action_severance', 'low', 'Membuka hitungan hak akhir karyawan ini; dibuat dan diisi bila belum ada.')
