"""Penjelasan tombol Nomor Seri."""
from odoo.addons.clickerp_guide.action_info import describe

describe('clickerp.serial.policy', 'action_start', 'high', 'Mulai meminta nomor seri di dokumen gudang sesuai aturan di layar ini.',
         effects=['Barang yang Anda pilih ditandai dilacak per nomor seri.', 'Dokumen yang belum selesai ikut diminta nomornya.',
                  'Pelacakan lot dan nomor seri dinyalakan untuk semua pengguna internal.'],
         undo='Klik “Hentikan” untuk berhenti meminta nomor; barangnya tetap ditandai dilacak.', check='Barang dan saat nomornya diminta sudah benar.',
         confirm='Ya, Mulai Nomor Seri')
describe('clickerp.serial.policy', 'action_stop', 'medium', 'Berhenti meminta nomor seri. Nomor yang sudah tercatat tetap tersimpan.',
         effects=['Barangnya tetap ditandai dilacak.'], undo='Klik “Mulai” untuk meminta nomor lagi.', confirm='Ya, Hentikan Nomor Seri')
describe('clickerp.serial.policy', 'action_preset_shipping', 'medium', 'Mengatur nomor seri hanya diminta saat barang dikirim.',
         effects=['Bila sudah dimulai, aturannya langsung berlaku.'], undo='Ubah lagi pilihan di daftarnya.')
describe('clickerp.serial.policy', 'action_preset_receiving', 'medium', 'Mengatur nomor seri diminta sejak barang diterima sampai dikirim.',
         effects=['Bila sudah dimulai, aturannya langsung berlaku.'], undo='Ubah lagi pilihan di daftarnya.')
describe('clickerp.serial.entry', 'action_confirm', 'high', 'Menyimpan nomor seri, lalu memvalidasi dokumennya.',
         effects=['Bila dokumennya tertahan hal lain, nomornya tetap tersimpan tanpa divalidasi.'],
         undo='Stok yang sudah divalidasi hanya bisa dikoreksi lewat retur.', check='Nomornya cocok dengan barang fisiknya.',
         opens='Jendela nomor seri ini sudah menampilkan barang dan nomornya')
describe('clickerp.serial.entry', 'action_save', 'medium', 'Menyimpan nomor seri yang sudah diisi tanpa memvalidasi dokumennya.',
         undo='Buka “Isi Nomor Seri” lagi untuk mengubahnya.')
