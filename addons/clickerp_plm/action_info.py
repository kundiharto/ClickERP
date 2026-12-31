"""Penjelasan tombol Perubahan Teknik (ECO)."""
from odoo.addons.clickerp_guide.action_info import asks_when, describe

describe('clickerp.eco.approval', 'action_approve', 'medium', 'Menyetujui perubahan teknik ini atas nama Anda.',
         effects=['Keputusan dan waktunya dicatat di riwayat.', 'Bila penerapannya terjadwal dan semua syarat terpenuhi, resepnya diganti saat tanggalnya tiba.'],
         undo='Klik “Tolak” selama perubahannya belum diterapkan.', check='Daftar perubahan dan order terdampak sudah diperiksa.')
describe('clickerp.eco.approval', 'action_reject', 'medium', 'Menolak perubahan teknik ini atas nama Anda.', undo='Klik “Setujui” bila kemudian disetujui.')
describe('clickerp.eco', 'action_cancel', 'high', 'Membatalkan perubahan teknik ini.',
         effects=['Revisi resep yang belum berlaku dan belum dipakai order produksi dihapus.', 'Daftar order terdampaknya dikosongkan.'],
         undo='“Kembalikan ke Draf” membuka ECO lagi, tetapi revisi resep yang terhapus harus dibuat ulang.', confirm='Ya, Batalkan ECO')
describe('mrp.bom', 'action_new_eco', 'medium', 'Membuat usulan perubahan teknik (ECO) baru untuk resep ini.', undo='Klik “Batalkan” di ECO-nya.')
describe('clickerp.eco', 'action_new_revision', 'medium', 'Membuat salinan resep untuk diubah, atau membuka yang sudah dibuat.',
         effects=['Resep lama tetap berlaku sampai perubahannya diterapkan.'], undo='“Batalkan” menghapus revisi yang belum dipakai.')
describe('clickerp.eco', 'action_next_stage', 'medium', 'Memajukan ECO ke tahap berikutnya.',
         effects=['Bila tahap itu perlu persetujuan, penyetujunya mendapat tugas.'],
         undo='Tidak ada tombol mundur satu tahap; hanya bisa “Batalkan” lalu “Kembalikan ke Draf”.')
describe('clickerp.eco', 'action_reset', 'medium', 'Membuka lagi ECO yang batal, mulai dari tahap pertama.',
         effects=['Persetujuan lama dihapus.'], undo='Klik “Batalkan” lagi.')
describe('clickerp.eco', 'action_compute_changes', 'low', 'Membandingkan revisi dengan resep lama dan memperbarui daftar perubahan serta order terdampak.')
describe('clickerp.eco', 'action_check_impact', 'low', 'Memperbarui daftar order dan pembelian yang terdampak perubahan ini.')
describe('clickerp.eco', 'action_impact_keep', 'medium', 'Menandai semua order yang belum diputuskan tetap memakai resep lama.',
         undo='Keputusan tiap baris masih bisa diubah sebelum diterapkan.')
describe('clickerp.eco', 'action_impact_update', 'medium', 'Menandai semua order yang belum diputuskan untuk diperbarui saat perubahan diterapkan.',
         undo='Keputusan tiap baris masih bisa diubah sebelum diterapkan.')


@asks_when('clickerp.eco', 'action_cancel')
def _ask_cancel(ecos):
    return bool(ecos.new_bom_id)
