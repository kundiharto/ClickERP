"""Penjelasan tombol jadwal kerja."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('clickerp.planning.slot', 'action_publish', 'medium', 'Menerbitkan shift supaya terlihat oleh karyawan; tombol ini tidak mengirim email.',
         undo='Klik “Jadikan Draf”.')
describe('clickerp.planning.slot', 'action_unpublish', 'medium', 'Mengembalikan shift ke draf.',
         undo='Klik “Terbitkan” lagi.')
describe('clickerp.planning.slot', 'action_auto_plan', 'medium', 'Mengisi shift terbuka dengan karyawan yang perannya cocok dan sedang bebas.',
         effects=['Yang jam kerjanya paling sedikit pada minggu itu didahulukan.'],
         undo='Ubah orangnya pada shift yang tidak cocok.')
describe('clickerp.planning.slot', 'action_send_changes', 'high', 'Mengirim email perubahan jadwal kepada karyawan yang terdampak.',
         effects=['Yang email kerjanya kosong tidak dikirimi dan tetap ditandai belum dikabarkan.'],
         undo='Tidak bisa ditarik setelah terkirim.', confirm='Ya, Kabarkan Perubahan')


@facts('clickerp.planning.slot', 'action_send_changes')
def _(slots):
    changed = slots.filtered('needs_notice')
    return [slots.env._('%s shift berubah dan belum dikabarkan.', len(changed))] if changed else []


describe('clickerp.planning.slot', 'action_take_open', 'medium', 'Mengambil shift terbuka ini menjadi shift Anda.',
         undo='Bila pelepasan shift diaktifkan dan belum lewat batasnya, klik “Saya Tidak Bisa Hadir”.')
describe('clickerp.planning.slot', 'action_take_switch', 'medium', 'Mengambil alih shift rekan yang minta ditukar.',
         effects=['Shift ini menjadi milik Anda.'],
         undo='Tidak ada tombol untuk mengembalikannya. Minta tukar lagi atau hubungi pengatur jadwal.')
describe('clickerp.planning.slot', 'action_ask_switch', 'medium', 'Menawarkan shift Anda untuk diambil rekan yang perannya sama.',
         effects=['Shift tetap milik Anda sampai ada yang mengambilnya.'],
         undo='Klik “Batalkan Permintaan Tukar” selama belum diambil.')
describe('clickerp.planning.slot', 'action_cancel_switch', 'medium', 'Membatalkan permintaan tukar shift Anda.',
         undo='Klik “Minta Tukar” lagi.')
describe('clickerp.planning.slot', 'action_unassign', 'medium', 'Melepas shift Anda sehingga menjadi shift terbuka.',
         undo='Selama masih terbuka, ambil lagi dengan “Saya Ambil”.')
describe('clickerp.planning.send.wizard', 'action_publish', 'medium', 'Menerbitkan shift pada rentang tanggal ini tanpa mengirim email.',
         effects=['Bila dipilih, shift yang bentrok dengan cuti menjadi shift terbuka.'],
         undo='Klik “Jadikan Draf” pada shiftnya.')
describe('clickerp.planning.send.wizard', 'action_publish_send', 'high', 'Menerbitkan shift pada rentang tanggal ini dan mengirim jadwalnya lewat email.',
         effects=['Bila dipilih, shift yang bentrok dengan cuti menjadi shift terbuka.'],
         undo='Email tidak bisa ditarik setelah terkirim.',
         opens='Jendela ini sudah meminta rentang tanggal dan menampilkan bentroknya')
describe('clickerp.planning.settings', 'action_save', 'medium', 'Menyimpan aturan pelepasan shift untuk semua karyawan.',
         undo='Ubah lagi pengaturannya.')
