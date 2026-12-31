from odoo.addons.clickerp_guide.action_info import describe

DOC = 'clickerp.documents.document'

describe(DOC, 'sheet_save_version', 'low', 'Menyimpan salinan isi spreadsheet saat ini ke riwayat versi.')
describe(DOC, 'action_toggle_collab', 'high', 'Menyalakan atau mematikan edit bersama pada spreadsheet ini.',
         effects=['Riwayat perubahan edit bersama dihapus dan dimulai dari awal.'],
         undo='Tombol yang sama mengubah modenya lagi, tetapi riwayat yang dihapus tidak kembali.',
         check='Tidak ada orang lain yang sedang mengisi spreadsheet ini.', confirm='Ya, Ubah Mode Edit')
describe('clickerp.spreadsheet.insert.wizard', 'action_insert', 'medium', 'Menyisipkan daftar atau tabel rekap data ke spreadsheet ini.',
         effects=['Ditambahkan sebagai lembar di spreadsheet.'], undo='Hapus lembar barunya.')
describe('clickerp.spreadsheet.new.wizard', 'action_create', 'medium', 'Membuat spreadsheet baru dari templat yang dipilih lalu membukanya.',
         undo='Pindahkan ke sampah di Dokumen.')
describe('clickerp.spreadsheet.ai.wizard', 'action_run', 'medium', 'Meminta AI membuat lembar, menyusun rumus, atau menjelaskan isi spreadsheet.',
         effects=['Permintaan Anda dikirim ke penyedia AI yang diatur.', 'Hanya pilihan membuat lembar yang mengubah spreadsheet.'],
         undo='Hapus lembar yang dibuat bila tidak dipakai.')
