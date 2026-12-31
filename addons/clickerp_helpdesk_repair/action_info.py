"""Penjelasan tombol perbaikan dari tiket."""
from odoo.addons.clickerp_guide.action_info import describe

describe('repair.order', 'action_request_quote', 'medium', 'Membuat draf penawaran untuk perbaikan ini dan menugaskannya ke Penjualan untuk diberi harga.',
         effects=['Orang Penjualan yang ditunjuk mendapat tugas di penawaran itu.', 'Belum ada yang dikirim ke pelanggan.'],
         undo='Penjualan bisa membatalkan penawarannya.')
describe('clickerp.repair.request', 'action_confirm', 'medium', 'Membuat order perbaikan dari tiket ini untuk dikerjakan Gudang.',
         effects=['Lampiran tiketnya ikut disalin.', 'Bila tiketnya sudah punya perbaikan yang masih berjalan, perbaikan itu yang dibuka.',
                  'Bila aturan garansi meminta keputusan Manajer Layanan, perbaikannya tercatat berbayar sampai diputuskan.'],
         undo='Gudang bisa membatalkan order perbaikannya.')
describe('clickerp.repair.warranty', 'action_confirm', 'medium', 'Menyimpan keputusan apakah perbaikan ini ditanggung garansi, dengan alasannya.',
         effects=['Harga di penawaran perbaikannya bisa ikut berubah.', 'Alasannya dicatat di riwayat.'],
         undo='Ubah lagi lewat “Ubah Garansi Perbaikan” selama perbaikannya belum ditutup.')
