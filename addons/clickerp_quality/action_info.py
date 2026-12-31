"""Penjelasan tombol Mutu: hasil pemeriksaan dan barang yang gagal."""
from odoo.addons.clickerp_guide.action_info import describe

CHECK_AGAIN = 'Klik “Periksa Ulang” untuk menilai ulang.'
describe('clickerp.quality.check', 'do_pass', 'medium', 'Menandai pemeriksaan ini lulus, dengan waktu dan nama pemeriksanya.', undo=CHECK_AGAIN)
describe('clickerp.quality.check', 'do_fail', 'medium', 'Menandai pemeriksaan ini gagal dan membuat peringatan mutu bila belum ada.',
         effects=['Bila pemeriksaannya wajib, barangnya ditahan agar tidak masuk stok atau terkirim sebelum diputuskan.'],
         undo='Klik “Periksa Ulang” untuk menilai ulang; peringatan mutunya tetap ada.')
describe('clickerp.quality.check', 'do_reset', 'medium', 'Mengosongkan hasil pemeriksaan supaya bisa dinilai ulang.',
         effects=['Bila barang gagalnya belum divalidasi, keputusan karantina atau pelepasannya ikut dibatalkan.'], undo='Klik “Lulus” atau “Gagal” lagi.')
describe('clickerp.quality.pass.wizard', 'action_confirm', 'medium', 'Menandai lulus semua pemeriksaan yang sudah memenuhi syarat di daftar ini.',
         undo='Klik “Periksa Ulang” pada pemeriksaan yang keliru.')
describe('clickerp.quality.fail.wizard', 'action_quarantine', 'high', 'Menahan jumlah yang gagal di karantina, lalu melanjutkan validasinya.',
         effects=['Jumlah yang gagal masuk lokasi karantina, sisanya mengikuti tujuan semula.', 'Catatannya ditulis di dokumen dan peringatan mutunya.'],
         undo='Setelah divalidasi, barang karantina hanya bisa dilepas, diretur, atau dibuang.',
         opens='Jendela barang gagal ini sudah menampilkan barang dan jumlahnya')
describe('clickerp.quality.fail.wizard', 'action_release', 'high', 'Melepas barang yang gagal pemeriksaan ke stok, atas keputusan Manajer Mutu.',
         effects=['Dari jendela validasi, validasi dokumennya dilanjutkan.', 'Dari karantina, barangnya langsung dipindahkan ke stok gudang.', 'Alasannya dicatat di riwayat.'],
         undo='Tidak bisa dibatalkan dari sini.', check='Alasan pelepasannya sudah ditulis.',
         opens='Jendela ini meminta alasan dan menampilkan jumlahnya')
