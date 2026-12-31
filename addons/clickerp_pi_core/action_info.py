"""Penjelasan tombol siklus produk, versi penawaran, masa berlaku, dan verifikasi."""
from odoo.addons.clickerp_guide.action_info import describe, facts

PRODUCT = ['product.template', 'product.product']

describe(PRODUCT, 'action_pi_request_verification', 'medium',
         'Membuka permintaan verifikasi teknis; bila belum ada yang menunggu, dibuat yang baru.',
         effects=['Keputusannya diambil Verifikator Teknis; status produk tidak berubah.'],
         undo='Permintaan yang belum diputuskan dapat dihapus oleh Admin Produk.')
describe(PRODUCT, 'action_pi_submit_review', 'medium', 'Mengajukan produk kandidat untuk ditinjau sebelum boleh dijual atau dibeli.',
         effects=['Status produk menjadi “Ditinjau”.'],
         undo='Tidak ada tombol untuk mengembalikannya ke kandidat. Admin Produk dapat mengeklik “Arsipkan Siklus”.')
describe(PRODUCT, 'action_pi_approve', 'high', 'Menyetujui produk sehingga boleh dijual dan dibeli.',
         effects=['Status menjadi “Disetujui”; pilihan dapat dijual dan dapat dibeli dinyalakan.',
                  'Ditolak bila verifikasi teknisnya belum lulus atau sudah kedaluwarsa.'],
         undo='Tidak bisa dikembalikan ke tinjauan. Bila keliru, klik “Hentikan Produk”.', confirm='Ya, Setujui Produk')
describe(PRODUCT, 'action_pi_activate', 'medium', 'Mengaktifkan produk yang sudah disetujui atau dihentikan.',
         effects=['Status menjadi “Aktif”; produk dapat dijual dan dibeli.'],
         undo='Klik “Hentikan Produk”.')
describe(PRODUCT, 'action_pi_discontinue', 'high', 'Menghentikan produk: tidak dapat ditawarkan atau dibeli lagi.',
         effects=['Pilihan dapat dijual dan dapat dibeli dimatikan.',
                  'Konten website yang memakai produk ini, bila ada, ditandai perlu ditinjau.'],
         undo='Klik “Aktifkan Produk” untuk menjual dan membelinya lagi.', confirm='Ya, Hentikan Produk')
describe(PRODUCT, 'action_pi_archive', 'critical', 'Mengarsipkan produk untuk seterusnya: tidak dijual, tidak dibeli, dan disembunyikan.',
         effects=['Pilihan dapat dijual dan dapat dibeli dimatikan.',
                  'Konten website yang memakai produk ini, bila ada, ditandai perlu ditinjau.'],
         undo='Tidak bisa dibatalkan: status “Diarsipkan” tidak bisa dibuka lagi dengan tombol mana pun.',
         check='Bila produk mungkin dijual lagi, pakai “Hentikan Produk” saja.', confirm='Ya, Arsipkan Produk')
describe(PRODUCT, 'action_pi_check_eligibility', 'low', 'Memeriksa ulang apakah produk layak ditawarkan dan menampilkan alasannya.')
describe(PRODUCT, 'action_pi_request_revalidation', 'medium', 'Membuat tugas untuk memeriksa ulang data komersial produk ini.',
         effects=['Tugas masuk proyek Revalidasi Komersial; bila sudah ada yang terbuka, tidak dibuat lagi.'],
         undo='Batalkan tugasnya di proyek Revalidasi Komersial.')

describe('pi.offer.version', 'action_submit', 'medium', 'Mengajukan harga versi ini untuk disetujui Penyetuju Harga selain Anda.',
         effects=['Status menjadi “Ditinjau” dan permintaan persetujuan dibuat.'],
         undo='Selama belum diputuskan, klik “Buka Persetujuan” lalu “Batalkan”; versinya kembali menjadi draf.',
         check='Harga jual dan tanggal berlakunya.')
describe('pi.offer.version', 'action_activate', 'high', 'Menjadikan versi ini harga yang berlaku untuk penawaran ke pelanggan.',
         effects=['Versi yang lebih lama digantikan.',
                  'Konten, aset, dan katalog yang memuat harga lama, bila ada, ditandai atau dipensiunkan.'],
         undo='Klik “Tarik” bila keliru. Versi lama tidak hidup lagi; buat revisi baru.', confirm='Ya, Aktifkan Harga')
describe('pi.offer.version', 'action_withdraw', 'high', 'Menarik versi ini sehingga produk tidak lagi dapat ditawarkan memakainya.',
         effects=['Konten website yang memuatnya, bila ada, ditandai perlu ditarik.',
                  'Aset dan katalog yang memuat harganya, bila ada, dipensiunkan.'],
         undo='Tidak bisa dibatalkan. Klik “Buat Revisi” untuk menyusun versi baru.', confirm='Ya, Tarik Versi')
describe('pi.offer.version', 'action_new_revision', 'medium', 'Membuat salinan draf versi ini untuk diubah, atau membuka draf yang sudah ada.',
         effects=['Versi yang berlaku sekarang tidak berubah.'],
         undo='Draf yang belum pernah diajukan dapat dihapus.')
describe('pi.offer.version', 'action_request_revalidation', 'medium', 'Membuat tugas untuk memeriksa ulang data versi penawaran ini.',
         effects=['Tugas masuk proyek Revalidasi Komersial; bila sudah ada yang terbuka, tidak dibuat lagi.'],
         undo='Batalkan tugasnya di proyek Revalidasi Komersial.')

describe('pi.validity', 'action_revoke', 'high', 'Mencabut masa berlaku sekarang juga, sebelum tanggal akhirnya.',
         effects=['Data ini langsung dianggap tidak berlaku.',
                  'Kelayakan produk terkait dihitung ulang dan tugas revalidasi dibuat.'],
         undo='Tidak bisa dibatalkan.', confirm='Ya, Cabut Masa Berlaku')
describe('pi.validity.renew', 'action_renew', 'medium', 'Menyimpan masa berlaku baru mulai sekarang sampai tanggal yang Anda pilih.',
         effects=['Catatan lama ditandai sudah diperbarui.'],
         undo='Bila tanggalnya keliru, buka catatan baru lalu klik “Perbarui” lagi.')

_FINAL = 'Hasil tidak bisa diubah atau dihapus. Bila keliru, buat verifikasi baru.'
describe('pi.verification', 'action_pass', 'high', 'Menyatakan hasil verifikasi ini lulus atas nama Anda.',
         undo=_FINAL, check='Isi catatan dan butir pemeriksaan sebelum memutuskan.', confirm='Ya, Nyatakan Lulus')
describe('pi.verification', 'action_pass_conditional', 'high', 'Menyatakan hasil verifikasi ini lulus dengan syarat, atas nama Anda.',
         undo=_FINAL, check='Syaratnya sudah ditulis di catatan.', confirm='Ya, Lulus Bersyarat')
describe('pi.verification', 'action_fail', 'high', 'Menyatakan hasil verifikasi ini gagal atas nama Anda.',
         effects=['Verifikasi teknis gagal: produk tidak dapat disetujui dan kandidat discovery-nya ditolak.',
                  'Verifikasi pemasok gagal: pemasok yang sedang ditinjau menjadi Ditolak.'],
         undo=_FINAL, confirm='Ya, Nyatakan Gagal')

describe('clickerp.domain.event', 'action_retry', 'low', 'Menjalankan ulang proses lanjutan yang gagal; yang sudah berhasil tidak diulang.')


@facts('pi.offer.version', 'action_activate')
def _(versions):
    _t = versions.env._
    old = versions.offer_id.active_version_id - versions
    return [_t('Versi aktif sekarang akan digantikan: %s.', ', '.join(old.mapped('display_name')))] if old else []


@facts('pi.offer.version', 'action_withdraw')
def _(versions):
    _t = versions.env._
    live = versions.filtered(lambda v: v.offer_id.active_version_id == v)
    return [_t('Sedang menjadi versi aktif: %s.', ', '.join(live.mapped('display_name')))] if live else []
