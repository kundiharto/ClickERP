"""Penjelasan tombol laporan penjualan dan target."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('clickerp.sales.report', 'action_lock', 'critical', 'Menyimpan angka periode ini secara permanen dan memberinya nomor laporan.',
         effects=['Angka perusahaan, tiap tim, dan tiap sales dihitung dan disimpan.'],
         undo='Tidak bisa dibatalkan. Bila angkanya salah, buat revisinya lewat “Buat Revisi”.',
         check='Data periode ini sudah lengkap.', confirm='Ya, Kunci Periode')
describe('clickerp.sales.report', 'action_revise', 'medium', 'Menyiapkan revisi laporan periode yang sudah dikunci.',
         effects=['Angka yang sudah dikunci tetap tersimpan.'], undo='Revisi yang belum dikunci belum mengubah laporan lama.')
describe('clickerp.sales.target.copy', 'action_copy', 'medium', 'Menyalin target periode asal ke periode tujuan.',
         effects=['Target tujuan yang sudah ada tidak ditimpa.'], undo='Target hasil salinan bisa diubah atau dihapus.')
describe('clickerp.sales.target', 'action_fill_from_actual', 'medium', 'Mengisi target yang masih kosong dengan hasil periode sebelumnya.',
         effects=['Target yang sudah terisi tidak diubah.'], undo='Angkanya bisa diubah langsung di tabel.')


@facts('clickerp.sales.report', 'action_lock')
def _(reports):
    return [reports.env._('Yang dikunci: %s.', report.display_name) for report in reports[:1]]
