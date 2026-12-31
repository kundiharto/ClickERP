"""Penjelasan tombol Kalibrasi Ulang dan hasil kalibrasi alat pelanggan."""
from odoo.addons.clickerp_guide.action_info import describe, facts


describe('clickerp.calibration.result', 'action_issue', 'high', 'Menerbitkan hasil kalibrasi: nomornya diberikan dan isinya dikunci.',
         effects=['Bila ini pengganti, hasil yang lama ditandai “Diganti”.',
                  'Bila alatnya sudah terdaftar, jatuh tempo kalibrasinya dihitung dari tanggal ini.'],
         undo='Tidak bisa diubah lagi. Bila ada yang salah, klik “Buat Pengganti” lalu terbitkan yang baru.',
         check='Angka ukur, alat standar, dan tanggalnya sudah benar.', confirm='Ya, Terbitkan Hasil')
describe('clickerp.calibration.certificate', 'action_save', 'high', 'Mencatat sertifikat laboratorium luar sebagai hasil kalibrasi yang langsung terbit.',
         effects=['Jatuh tempo kalibrasi alatnya dihitung dari tanggal ini.',
                  'Baris yang berisi beberapa alat dipecah menjadi satu baris per alat.'],
         undo='Tidak bisa diubah atau dihapus setelah disimpan.', check='Tanggal dan nomor sertifikat setiap alat sudah benar.',
         opens='Jendela isian sertifikat; isinya ditulis sendiri sebelum disimpan.')

describe('clickerp.calibration.result', 'action_submit', 'medium', 'Mengajukan hasil yang sudah lengkap untuk diperiksa dan diterbitkan.',
         effects=['Isinya terkunci selama menunggu diterbitkan.'], undo='Klik “Tarik Kembali” selama belum diterbitkan.')
describe('clickerp.calibration.result', 'action_recall', 'medium', 'Menarik hasil yang menunggu diterbitkan supaya bisa diubah lagi.', undo='Klik “Ajukan” lagi setelah selesai.')
describe('clickerp.calibration.result', 'action_reject', 'medium', 'Mengembalikan hasil ke teknisi untuk diperbaiki.',
         check='Isi “Yang Perlu Diperbaiki” dulu.', undo='Teknisi mengajukannya lagi dengan “Ajukan”.')
describe('clickerp.calibration.result', 'action_replace', 'medium', 'Membuat salinan draf untuk membetulkan hasil yang sudah terbit.',
         effects=['Hasil lama tetap berlaku sampai penggantinya diterbitkan.', 'Bila draf penggantinya sudah ada, draf itu yang dibuka.'],
         undo='Draf penggantinya bisa dihapus selama belum diajukan.')
describe('clickerp.customer.unit', 'action_results', 'medium', 'Membuka lembar hasil kalibrasi untuk setiap alat; yang belum ada dibuat sebagai draf.',
         effects=['Saat lembarnya dibuat, baris yang berisi beberapa alat dipecah menjadi satu baris per alat.'], undo='Lembar yang masih draf bisa dihapus.')
describe('stock.picking', 'action_calibration_results', 'medium', 'Membuat lembar hasil kalibrasi draf untuk setiap alat di surat jalan ini, lalu membukanya.',
         effects=['Lembar yang sudah ada tidak dibuat dua kali.'], undo='Lembar yang masih draf bisa dihapus.')
describe('clickerp.customer.unit', 'action_quote', 'medium', 'Membuat draf penawaran kalibrasi ulang untuk diperiksa sales. Belum dikirim ke pelanggan.',
         effects=['Dari satu alat, alat lain milik pelanggan itu yang sudah waktunya ikut ditawarkan.',
                  'Alatnya ditandai sudah ditawarkan, dan tundaan pengingatnya dihapus.'],
         undo='Batalkan penawarannya; alatnya kembali bisa ditawarkan.')
describe('clickerp.customer.unit.hold', 'action_apply', 'medium', 'Menunda atau menghentikan pengingat kalibrasi alat yang dipilih, dengan alasannya.',
         effects=['Bila memilih “Jangan ingatkan lagi”, alatnya diarsipkan.'],
         undo='Tundaan bisa diubah tanggalnya. Alat yang diarsipkan bisa dikembalikan lewat menu Aksi.')
describe('clickerp.recal.policy', 'action_fetch', 'low', 'Membaca pengiriman sekarang dan menambahkan alat yang perlu dikalibrasi ulang ke daftar.')


@facts('clickerp.calibration.result', 'action_issue')
def _issue(results):
    waiting = results.filtered(lambda r: r.state == 'review')
    failed = waiting.filtered(lambda r: r.verdict == 'fail')
    lines = [results.env._('%s hasil diterbitkan.', len(waiting))] if len(results) > 1 else []
    return lines + ([results.env._('%s hasil berkesimpulan di luar batas.', len(failed))] if failed else [])
