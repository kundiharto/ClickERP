"""Penjelasan tombol spesifikasi, dampak perubahan spesifikasi, dan masa berlaku dokumen."""
from odoo.addons.clickerp_guide.action_info import describe

describe('pi.product.spec', 'action_verify', 'medium', 'Menyatakan nilai spesifikasi ini sesuai datasheet atau hasil uji, atas nama Anda.',
         effects=['Mengubah nilainya nanti membatalkan verifikasi.'],
         undo='Klik “Batalkan Verifikasi”.', confirm='Ya, Verifikasi Spesifikasi')
describe('pi.product.spec', 'action_unverify', 'medium', 'Mencabut tanda terverifikasi pada spesifikasi ini.',
         undo='Klik “Verifikasi” lagi.')
describe('pi.spec.impact', 'action_done', 'medium', 'Menandai dampak perubahan spesifikasi ini sudah Anda periksa.',
         effects=['Bila tidak ada dampak lain yang terbuka, tanda perlu diperiksa pada aset atau katalog ikut hilang.'],
         undo='Tidak ada tombol untuk membukanya lagi.')
describe('pi.document.validity.wizard', 'action_apply', 'medium', 'Menyimpan masa berlaku dokumen produk ini.',
         effects=['Masa berlaku sebelumnya, bila ada, ditandai sudah diperbarui.', 'Kelayakan produk dihitung ulang.'],
         undo='Simpan lagi dengan tanggal yang benar.')
describe(['product.template', 'product.product'], 'action_pi_prepare_core_specs', 'medium',
         'Menyiapkan baris kosong untuk spesifikasi inti kategori produk ini yang belum ada.',
         undo='Baris yang tidak diperlukan dapat dihapus.')
