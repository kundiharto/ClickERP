"""Penjelasan tombol pencocokan PO pelanggan."""
from odoo.addons.clickerp_guide.action_info import describe

M = 'clickerp.po.match'
describe(M, 'action_read', 'medium', 'Membaca berkas atau tempelan PO dan memasangkan barisnya dengan penawaran.',
         effects=['Baris PO yang sudah ada diganti dengan hasil bacaan.'], undo='Perbaiki barisnya di tabel, atau baca ulang.')
describe(M, 'action_type', 'medium', 'Menyiapkan daftar barang dari penawaran supaya jumlah dan harga PO diketik sendiri.',
         undo='Barisnya bisa diubah di tabel.')
describe(M, 'action_match', 'medium', 'Menyimpan hasil bahwa PO pelanggan sesuai dengan penawaran.',
         effects=['Nomor PO dicatat di pesanan.'], undo='Hasil yang disimpan tidak bisa diubah. Mulai lagi lewat “Cocokkan PO” di penawaran.')
describe(M, 'action_accept', 'medium', 'Menyimpan PO sebagai diterima walau berbeda dari penawaran, dengan alasan.',
         effects=['Nomor PO dan daftar perbedaannya dicatat di pesanan.'], undo='Hasil yang disimpan tidak bisa diubah. Mulai lagi lewat “Cocokkan PO” di penawaran.',
         check='Penawaran tidak ikut diubah.')
describe(M, 'action_revise', 'medium', 'Menyimpan perbedaan PO lalu membuka penawaran sebagai revisi untuk Anda isi sendiri.',
         undo='Klik “Batalkan Revisi” di penawaran selama isinya belum diubah.')
describe(M, 'action_revise_fill', 'medium', 'Membuka revisi penawaran dan mengisi jumlah serta harga mengikuti PO.',
         effects=['Yang tidak jelas dibiarkan dan disebutkan supaya Anda periksa.'],
         undo='Ubah lagi barisnya di draf revisi, atau kembalikan angkanya lalu klik “Batalkan Revisi”.')
