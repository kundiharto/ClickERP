"""Penjelasan tombol verifikasi kemampuan, merek, usulan kategori, dan tabel konversi."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('pi.product.capability', 'action_verify', 'medium', 'Menyatakan data kemampuan ini sudah diperiksa dan benar, atas nama Anda.',
         effects=['Data yang Anda isi sendiri meminta alasan dulu, dan hanya boleh oleh peran tertentu.',
                  'Mengubah nilainya nanti membatalkan verifikasi.'], undo='Klik “Batalkan Verifikasi”.')
describe('pi.self.verify.wizard', 'action_confirm', 'medium', 'Memverifikasi data yang Anda isi sendiri dengan alasan yang dicatat.',
         effects=['Data ditandai diverifikasi oleh pengisinya sendiri.'], undo='Klik “Batalkan Verifikasi” pada datanya.')
describe('pi.product.capability', 'action_confirm_manufacturer', 'medium', 'Menandai data terverifikasi ini sudah dikonfirmasi pabrikannya.',
         undo='Klik “Batalkan Verifikasi”, lalu verifikasi ulang.', check='Ada bukti konfirmasi dari pabrikan.')
describe('pi.product.capability', 'action_reset_draft', 'medium', 'Mencabut verifikasi sehingga data ini kembali menjadi draf.',
         undo='Verifikasi ulang datanya.')

describe('pi.brand', 'action_approve', 'medium', 'Menjadikan merek ini aktif, baik usulan baru maupun yang pernah dihentikan.',
         undo='Klik “Tidak Diproduksi Lagi”.')
describe('pi.brand', 'action_discontinue', 'medium', 'Menandai merek ini tidak diproduksi lagi.', undo='Klik “Aktifkan Lagi”.')
describe('pi.brand', 'action_reject', 'medium', 'Menolak usulan merek dan mengarsipkannya.',
         effects=['Ditolak bila merek ini masih dipakai produk.'], undo='Tidak ada tombol untuk mengaktifkannya lagi.',
         check='Alasannya sudah ditulis di Catatan Keputusan.')
describe('pi.brand.merge', 'action_merge', 'critical', 'Menggabungkan merek ke satu merek yang dipertahankan.',
         effects=['Produknya pindah ke merek yang dipertahankan.', 'Nama merek lama menjadi Nama Lain dan mereknya diarsipkan.'],
         undo='Tidak bisa dibatalkan dengan satu tombol.', check='Merek yang dipertahankan sudah benar.', confirm='Ya, Gabungkan Merek')

describe('pi.category.proposal', 'action_approve', 'medium', 'Membuat kategori baru dari usulan ini.',
         effects=['Kategorinya langsung bisa dipakai semua orang.'],
         undo='Usulan tidak bisa dibuka lagi; kategorinya dibetulkan di daftar kategori.',
         check='Belum ada kategori yang sama.', confirm='Ya, Buat Kategori')
describe('pi.category.proposal', 'action_merge', 'medium', 'Memakai kategori yang sudah ada untuk usulan ini.',
         effects=['Nama usulan ditambahkan sebagai sinonim kategori itu.'], undo='Tidak ada tombol untuk membuka usulan lagi.')
describe('pi.category.proposal', 'action_reject', 'medium', 'Menolak usulan kategori ini.',
         undo='Tidak ada tombol untuk membuka usulan lagi.', check='Alasannya sudah ditulis di Catatan Keputusan.')

describe('pi.measurement.lookup.import', 'action_import', 'medium', 'Mengimpor tabel konversi dari berkas.',
         effects=['Bila “Ganti Tabel Lama” dicentang, tabel lama yang isinya berbeda dinonaktifkan.'],
         undo='Impor lagi berkas yang benar dengan “Ganti Tabel Lama”.')


@facts('pi.brand.merge', 'action_merge')
def _(wizards):
    wizard = wizards[:1]
    losers = wizard.brand_ids - wizard.target_id
    if not losers or not wizard.target_id:
        return []
    return [wizards.env._('%(a)s digabung ke %(b)s.', a=', '.join(losers.mapped('name')), b=wizard.target_id.display_name)]
