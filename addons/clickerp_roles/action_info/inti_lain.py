"""Penjelasan tindakan inti di luar transaksi (CRM, karyawan, pesan, pemasaran, proyek, pengaturan) dan tindakan di menu Tindakan."""
from odoo.addons.clickerp_guide.action_info import ACTIONS, ADDED, ASKS, FACTS, asks_when, describe, facts

SENT = 'Tidak bisa ditarik setelah terkirim.'

# ---------------------------------------------------------------------- CRM
describe('crm.lead', 'action_set_won_rainbowman', 'medium', 'Menandai peluang ini berhasil dan memindahkannya ke tahap menang.',
         effects=['Peluang keberhasilannya menjadi 100%.'], undo='Pindahkan lagi ke tahap sebelumnya di bilah tahap.')
describe('crm.lead', 'action_convert_to_opportunity', 'medium', 'Menjadikan lead ini peluang dan menghubungkannya dengan kontak.',
         effects=['Bila belum ada kontak yang cocok, kontaknya dibuat.'], undo='Tidak ada tombol untuk mengembalikannya menjadi lead.')
describe('crm.lead', 'action_restore', 'medium', 'Membuka lagi lead yang gagal dan menghitung ulang peluangnya.', undo='Klik “Gagal” lagi.')
describe('crm.lead', 'action_set_automated_probability', 'low', 'Memakai lagi peluang keberhasilan yang dihitung otomatis.')
describe('crm.lead2opportunity.partner.mass', 'action_apply', 'high', 'Menjadikan lead terpilih peluang, dan bila dipilih, menggabungkan duplikatnya.',
         undo='Penggabungan tidak bisa dibatalkan.', opens='Jendela ini sudah menampilkan lead dan duplikat yang akan diproses')
describe('crm.team', 'action_assign_leads', 'high', 'Membagikan lead ke anggota tim sesuai kapasitasnya.',
         effects=['Lead duplikat yang ditemukan digabungkan.', 'Hasil pembagiannya dicatat di riwayat tim.'],
         undo='Penanggung jawab bisa diganti lagi per lead; penggabungan duplikat tidak bisa dibatalkan.', confirm='Ya, Tugaskan Lead')
describe('res.config.settings', 'action_crm_assign_leads', 'high', 'Membagikan lead ke anggota semua tim yang ikut pembagian otomatis.',
         effects=['Lead duplikat yang ditemukan digabungkan.'],
         undo='Penanggung jawab bisa diganti lagi per lead; penggabungan duplikat tidak bisa dibatalkan.', confirm='Ya, Tugaskan Lead')
describe('crm.lead.pls.update', 'action_update_crm_lead_probabilities', 'medium', 'Menyimpan dasar perhitungan peluang dan menghitung ulang semua lead.',
         undo='Ubah lagi dasar perhitungannya, lalu perbarui ulang.')

# ---------------------------------------------------------------------- kalender
describe('calendar.event', 'action_confirm', 'high', 'Mengonfirmasi acara draf, menandai waktunya sibuk, dan mengabari pesertanya.',
         effects=['Undangan dikirim bila waktu acaranya belum lewat.'],
         undo='Undangan yang sudah terkirim tidak bisa ditarik. Jadwalnya masih bisa diubah atau diarsipkan.', confirm='Ya, Konfirmasi Acara')
describe('calendar.event', 'action_sendmail', 'medium', 'Mengirim email undangan ke peserta acara ini.',
         effects=['Tidak ada yang terkirim bila akun Anda belum punya alamat email.'], undo=SENT)
describe('calendar.attendee', 'do_accept', 'medium', 'Menandai undangan ini diterima dan mencatatnya di acara.', undo='Pilih “Tolak” atau “Tidak pasti”.')
describe('calendar.attendee', 'do_decline', 'medium', 'Menandai undangan ini ditolak dan mencatatnya di acara.', undo='Pilih “Terima”.')
describe('calendar.attendee', 'do_tentative', 'medium', 'Menandai kehadiran di acara ini masih belum pasti.', undo='Pilih “Terima” atau “Tolak”.')
describe('mail.activity.schedule', 'action_create_calendar_event', 'medium', 'Membuat aktivitasnya, lalu membuka kalender untuk memilih waktunya.',
         undo='Batalkan aktivitasnya di riwayat dokumennya.')
RESTORE = 'Acaranya bisa dikembalikan dari daftar yang diarsipkan.'
describe('calendar.event.archive.or.unlink.wizard', 'action_archive', 'medium', 'Mengarsipkan acara sesuai pilihan pengulangannya, tanpa mengirim pemberitahuan.', undo=RESTORE)
describe('calendar.event.archive.or.unlink.wizard', 'action_unlink', 'critical', 'Menghapus acara sesuai pilihan pengulangannya, tanpa mengirim pemberitahuan.',
         undo='Tidak bisa dikembalikan.', opens='Jendela ini sendiri konfirmasi penghapusannya')
describe('calendar.event.archive.or.unlink.wizard', 'action_send_mail_and_archive', 'high', 'Mengirim email pembatalan, lalu mengarsipkan acaranya.',
         undo=RESTORE + ' Email yang terkirim tidak bisa ditarik.', opens='Jendela ini sudah menampilkan penerima dan pesannya')
describe('calendar.event.archive.or.unlink.wizard', 'action_send_mail_and_unlink', 'critical', 'Mengirim email pembatalan, lalu menghapus acaranya.',
         undo='Tidak bisa dikembalikan.', opens='Jendela ini sudah menampilkan penerima dan pesannya')
describe('calendar.event.multi.archive.or.unlink.wizard', 'action_archive', 'medium', 'Mengarsipkan semua acara terpilih, tanpa mengirim pemberitahuan.', undo=RESTORE)
describe('calendar.event.multi.archive.or.unlink.wizard', 'action_unlink', 'critical', 'Menghapus semua acara terpilih, tanpa mengirim pemberitahuan.',
         undo='Tidak bisa dikembalikan.', opens='Jendela ini sendiri konfirmasi penghapusannya')
describe('calendar.event.multi.archive.or.unlink.wizard', 'action_send_mails_and_archive', 'high', 'Mengirim email pembatalan, lalu mengarsipkan acara terpilih.',
         undo=RESTORE + ' Email yang terkirim tidak bisa ditarik.', opens='Jendela ini sendiri konfirmasinya')
describe('calendar.event.multi.archive.or.unlink.wizard', 'action_send_mails_and_unlink', 'critical', 'Mengirim email pembatalan, lalu menghapus acara terpilih.',
         undo='Tidak bisa dikembalikan.', opens='Jendela ini sendiri konfirmasi penghapusannya')

# ---------------------------------------------------------------------- karyawan, absensi, pengeluaran
describe('hr.employee', 'action_toggle_primary_bank_account_trust', 'high', 'Menandai rekening utama karyawan tepercaya atau tidak untuk pembayaran keluar.',
         undo='Klik tombol yang sama sekali lagi.', check='Nomor rekeningnya sudah dipastikan milik karyawan itu.', confirm='Ya, Ubah Status Rekening')
describe('hr.bank.account.allocation.wizard', 'action_save', 'medium', 'Menyimpan pembagian gaji ke rekening karyawan beserta status tepercayanya.',
         undo='Buka “Alokasi Gaji” lagi dan ubah pembagiannya.')
describe('hr.employee', 'action_cancel_departure', 'high', 'Membatalkan proses keluar: karyawannya aktif lagi dan akhir kontraknya dikembalikan.',
         effects=['Catatan proses keluarnya dihapus.', 'Versi data karyawan yang terhapus saat proses keluar tidak dikembalikan.'],
         undo='Buat lagi lewat “Akhir Kerja Sama” di menu Tindakan.', check='Akun penggunanya, bila sempat dinonaktifkan.',
         confirm='Ya, Batalkan Proses Keluar')
describe('hr.employee', 'generate_random_barcode', 'medium', 'Mengisi nomor badge karyawan dengan angka acak baru.',
         effects=['Badge lama tidak dikenali lagi.'], undo='Ketik lagi nomor lamanya.')
describe('hr.employee.create.version.wizard', 'action_create_versions', 'medium', 'Membuat versi data baru bertanggal itu untuk karyawan terpilih.',
         undo='Hapus versinya di halaman tiap karyawan.')
describe('res.users', 'action_create_employee', 'medium', 'Membuat data karyawan dari pengguna ini.', undo='Arsipkan karyawannya.')
describe('resource.calendar', 'action_duplicate_and_apply_to_employee', 'medium', 'Menyalin jadwal kerja ini dan memasangnya pada karyawan yang tadi dibuka.',
         effects=['Jadwal aslinya tidak berubah.'], undo='Pilih lagi jadwal lama di data karyawannya.', confirm='Ya, Salin Jadwal Kerja')
describe('homework.location.wizard', 'set_employee_location', 'medium', 'Menyimpan lokasi kerja karyawan untuk tanggal itu atau tiap minggunya.',
         undo='Atur ulang lokasinya.')
describe('homework.location.wizard', 'delete_employee_location', 'medium', 'Menghapus lokasi kerja yang diatur untuk hari itu.',
         undo='Atur lagi lokasinya.', confirm='Ya, Hapus Lokasi')
describe('res.config.settings', 'regenerate_kiosk_key', 'high', 'Membuat alamat kios absensi yang baru.',
         effects=['Alamat kios yang lama tidak bisa dipakai lagi.'], undo='Tidak bisa dibatalkan. Buka alamat barunya di perangkat kios.',
         confirm='Ya, Buat Alamat Baru')

describe('hr.attendance', 'action_mark_reviewed', 'low', 'Menandai peringatan perubahan data pada absensi ini sudah ditinjau.')
describe('hr.attendance', 'action_validate', 'medium', 'Mengesahkan absensi terpilih dan menjalankan aturan waktunya.', undo='Klik “Tolak”, lalu “Reset to Draft”.')
describe('hr.attendance', 'action_refuse', 'medium', 'Menolak absensi terpilih beserta catatan lembur yang dibuat darinya.', undo='Klik “Reset to Draft”, lalu “Validate”.')
describe('hr.attendance', 'action_reset_to_draft', 'medium', 'Mengembalikan absensi terpilih ke draf supaya bisa diperiksa lagi.', undo='Klik “Validate” atau “Tolak”.')

describe('hr.expense', 'action_approve', 'medium', 'Menyetujui pengeluaran dan membuat draf dokumen pembukuannya.',
         effects=['Bila ada pengeluaran yang tampak ganda, Anda ditanya dulu.'],
         undo='Klik “Reset” selama dokumen pembukuannya masih draf.', check='Jumlah, kategori, dan buktinya.')
describe('hr.expense.approve.duplicate', 'action_approve', 'high', 'Menyetujui pengeluaran walau tampak ganda dan membuat draf pembukuannya.',
         undo='Klik “Reset” di pengeluarannya selama dokumen pembukuannya masih draf.', opens='Jendela ini sendiri konfirmasinya')
describe('hr.expense.approve.duplicate', 'action_refuse', 'high', 'Menolak pengeluaran yang diajukan karena ganda.',
         effects=['Alasannya dicatat di riwayat pengeluarannya.'], undo='Klik “Reset” di pengeluarannya.', opens='Jendela ini sendiri konfirmasinya')
describe('hr.expense.refuse.wizard', 'action_refuse', 'high', 'Menolak pengeluaran dengan alasan yang Anda tulis.',
         effects=['Alasannya dicatat di riwayat pengeluaran.', 'Draf dokumen pembukuannya dihapus atau dibalik.'],
         undo='Klik “Reset” di pengeluarannya.', opens='Jendela isian alasan ini sendiri konfirmasinya')
describe('hr.expense', 'action_reset', 'medium', 'Mengembalikan pengeluaran ke draf.',
         effects=['Draf dokumen pembukuannya dihapus atau dibalik.'], undo='Ajukan dan setujui lagi.')
describe('hr.expense', 'action_cap_reimbursement_to_policy', 'medium', 'Menyetujui sebatas jatah jabatan dan menolak kelebihannya.',
         effects=['Pengeluarannya dipecah dua.', 'Draf dokumen pembukuan dibuat untuk bagian yang disetujui.'],
         undo='“Reset” mengembalikan ke draf, tetapi pecahannya tidak digabung lagi.')
describe('hr.expense.split.wizard', 'action_split_expense', 'medium', 'Memecah pengeluaran menjadi beberapa baris sesuai isian.',
         effects=['Lampirannya disalin ke tiap pecahan.'], undo='Tidak ada tombol gabung. Betulkan atau hapus pecahan yang masih draf.')

# ---------------------------------------------------------------------- cuti
describe('hr.leave', 'action_approve', 'medium', 'Menyetujui permintaan cuti.',
         effects=['Bila jenis cutinya butuh dua persetujuan, persetujuan pertama belum mengesahkannya.',
                  'Saat disahkan, waktunya tercatat tidak bekerja.'],
         undo='Klik “Tolak” atau “Kembali ke Persetujuan” bila Anda berhak.')
describe('hr.leave', 'action_refuse', 'medium', 'Menolak permintaan cuti, termasuk yang sudah disetujui.',
         effects=['Karyawan yang punya akun dikabari.', 'Acara cutinya di kalender diarsipkan.'],
         undo='Petugas Cuti bisa klik “Kembali ke Persetujuan”.')
describe('hr.leave', 'action_back_to_approval', 'medium', 'Mengembalikan cuti ke antrean persetujuan.',
         effects=['Acara kalender dan jadwal tidak bekerjanya dicabut.'], undo='Setujui atau tolak lagi.')
describe('hr.leave.allocation', 'action_approve', 'medium', 'Menyetujui jatah cuti untuk karyawan.',
         effects=['Bila butuh dua persetujuan, persetujuan pertama belum menambah jatah.'],
         undo='Klik “Tolak” bila Anda berhak.')
describe('hr.leave.allocation', 'action_refuse', 'medium', 'Menolak jatah cuti, termasuk yang sudah disetujui.',
         undo='Bila tombol persetujuannya tidak muncul lagi, ajukan jatah baru.')
describe('hr.leave.generate.multi.wizard', 'action_generate_time_off', 'high', 'Membuat cuti untuk banyak karyawan sekaligus.',
         effects=['Cuti sehari yang bentrok ditolak; yang lebih panjang dipecah.'],
         undo='Tolak cuti yang dibuat; cuti lama yang tertolak atau terpecah diperbaiki satu per satu.',
         opens='Jendela ini sudah menampilkan karyawan dan tanggalnya')
describe('hr.leave.allocation.generate.multi.wizard', 'action_generate_allocations', 'high', 'Membuat jatah cuti untuk banyak karyawan sekaligus.',
         effects=['Yang berhak Anda setujui langsung disetujui.'], undo='Tolak jatah yang dibuat.',
         opens='Jendela ini sudah menampilkan karyawan dan jumlahnya')
describe('load.public.holiday.wizard', 'action_add_public_holidays', 'medium', 'Menambahkan hari libur nasional tahun itu ke kalender kerja.',
         effects=['Tidak ada yang ditambahkan selama masih ada libur tanpa jenis.'], undo='Hapus hari liburnya di daftar hari libur.')

# ---------------------------------------------------------------------- rekrutmen
describe(['applicant.get.refuse.reason', 'applicant.refuse.single'], 'action_refuse_reason_apply', 'high', 'Menolak lamaran dengan alasannya dan mengarsipkannya.',
         effects=['Bila “kirim email” dicentang, pelamar dikirimi email penolakan.'],
         undo='Klik “Pulihkan” di lamarannya. Email yang terkirim tidak bisa ditarik.', opens='Jendela ini sudah menampilkan alasan dan emailnya')
describe('hr.applicant', 'action_unarchive', 'medium', 'Membuka lagi lamaran yang ditolak atau diarsipkan.',
         effects=['Lamarannya kembali ke tahap pertama dan alasan penolakannya dikosongkan.'], undo='Klik “Tolak” lagi.')
describe('hr.applicant', 'action_create_meeting', 'medium', 'Membuka kalender untuk menjadwalkan wawancara.',
         effects=['Bila pelamarnya belum punya kontak, kontaknya dibuat.'], undo='Tutup kalendernya; kontak yang sudah dibuat tetap ada.')
describe('job.add.applicants', 'action_add_applicants_to_job', 'medium', 'Membuat lamaran baru bagi pelamar terpilih di lowongan yang dipilih.',
         undo='Arsipkan lamaran barunya.')
describe('talent.pool.add.applicants', 'action_add_applicants_to_pool', 'medium', 'Memasukkan pelamar terpilih ke kelompok talenta.',
         undo='Keluarkan dari kelompoknya di data talenta.')

# ---------------------------------------------------------------------- pesan dan aktivitas
describe('mail.activity', 'action_done', 'medium', 'Menandai aktivitas selesai dan mencatatnya di riwayat dokumennya.',
         undo='Tidak bisa dibatalkan. Buat aktivitas baru bila masih perlu.')
describe('mail.activity', 'action_done_redirect_to_other', 'medium', 'Menandai aktivitas selesai dan mencatatnya di riwayat dokumennya.',
         undo='Tidak bisa dibatalkan. Buat aktivitas baru bila masih perlu.')
describe('mail.activity', 'action_reschedule_today', 'medium', 'Memindahkan tenggat aktivitas ke hari ini.', undo='Ubah lagi tenggatnya.')
describe('mail.activity', 'action_reschedule_tomorrow', 'medium', 'Memindahkan tenggat aktivitas ke besok.', undo='Ubah lagi tenggatnya.')
describe('mail.activity', 'action_reschedule_nextweek', 'medium', 'Memindahkan tenggat aktivitas ke Senin minggu depan.', undo='Ubah lagi tenggatnya.')
describe('mail.activity.schedule', 'action_schedule_activities_done', 'medium', 'Mencatat aktivitas ini sebagai sudah dikerjakan.',
         undo='Tidak bisa dibatalkan.')
describe('mail.activity.schedule', 'action_schedule_plan', 'medium', 'Menjadwalkan semua aktivitas dalam rencana ini.',
         effects=['Tiap dokumen mendapat catatan bahwa rencananya dimulai.'], undo='Batalkan aktivitasnya satu per satu.')
describe('mail.blacklist', 'action_add', 'medium', 'Memasukkan alamat ini ke daftar hitam surel massal.', undo='Keluarkan lagi dari daftar hitam.')
describe('mail.blacklist.remove', 'action_unblacklist_apply', 'medium', 'Mengeluarkan alamat ini dari daftar hitam, sehingga bisa dikirimi lagi.',
         undo='Masukkan lagi ke daftar hitam.')
describe('mail.compose.message', 'action_update_message', 'medium', 'Menyimpan perubahan pada pesan yang sudah ada di riwayat.',
         effects=['Email yang sudah terkirim tidak berubah.'], undo='Sunting lagi pesannya.')
describe('mail.mail', 'send', 'medium', 'Mengirim email yang dipilih sekarang juga.', undo=SENT, check='Penerima dan isinya.')
describe('mail.mail', 'action_send_and_close', 'medium', 'Mengirim email yang dipilih sekarang juga.', undo=SENT, check='Penerima dan isinya.')
describe('mail.mail', 'action_retry', 'medium', 'Memasukkan email ke antrean supaya dikirim ulang otomatis.', undo='Klik “Batalkan Email” selama belum terkirim.')
describe('mail.mail', 'mark_outgoing', 'medium', 'Memasukkan email ke antrean supaya dikirim ulang otomatis.', undo='Klik “Batalkan Email” selama belum terkirim.')
describe('mail.mail', 'cancel', 'medium', 'Membatalkan email yang belum terkirim.', undo='Klik “Ulangi” untuk memasukkannya lagi ke antrean.')
describe('mail.message.schedule', 'force_send', 'medium', 'Mengirim pemberitahuan terjadwal ini sekarang juga.', undo=SENT)
describe('mail.scheduled.message', 'post_message', 'medium', 'Mengirim pesan terjadwal ini sekarang, tanpa menunggu jadwalnya.', undo=SENT)
describe('mail.followers.edit', 'edit_followers', 'medium', 'Menambah atau melepas pengikut pada dokumen terpilih.',
         effects=['Bila pemberitahuan dicentang, pengikut baru dikabari.'], undo='Jalankan lagi dengan pilihan kebalikannya.')
describe('mail.template.reset', 'reset_template', 'high', 'Mengembalikan templat email terpilih ke isi aslinya.',
         undo='Tidak bisa dibatalkan. Perubahan Anda harus diketik ulang.', opens='Jendela ini sendiri konfirmasinya')
describe('mail.template', 'create_action', 'medium', 'Menambahkan templat ini ke menu Tindakan dokumennya.', undo='Klik “Hapus Konteks Action”.')
describe('mail.template', 'unlink_action', 'medium', 'Mencabut templat ini dari menu Tindakan.', undo='Klik “Tambahkan Konteks Action”.')
describe('discuss.channel', 'action_unfollow', 'medium', 'Keluar dari percakapan ini, atau menyembunyikannya bila tidak bisa ditinggalkan.',
         undo='Gabung atau buka lagi percakapannya; percakapan tertutup perlu diundang ulang.')
describe('discuss.channel', 'channel_join', 'medium', 'Bergabung ke percakapan ini.', undo='Klik “Keluar”.')
describe('discuss.channel.rtc.session', 'action_disconnect', 'medium', 'Memutus peserta ini dari panggilan.', undo='Ia bisa bergabung lagi.')
describe('fetchmail.server', 'button_confirm_login', 'medium', 'Menguji sambungan lalu mengaktifkan pengambilan email dari server ini.',
         undo='Klik “Reset Confirmation”.')
describe('fetchmail.server', 'set_draft', 'medium', 'Menghentikan pemakaian server email masuk ini sampai dikonfirmasi lagi.', undo='Klik “Test & Konfirmasi”.')
describe('fetchmail.server', 'fetch_mail', 'medium', 'Mengambil email masuk sekarang dan mengolahnya.', undo='Tidak bisa dibatalkan.')

# ---------------------------------------------------------------------- pemasaran dan survei
describe('mailing.mailing', 'action_launch', 'high', 'Memasukkan kiriman massal ini ke antrean supaya dikirim ke semua penerimanya.',
         undo='Klik “Batal” selama masih di antrean. Yang sudah terkirim tidak bisa ditarik.', check='Penerima, subjek, dan isinya.', confirm='Ya, Kirim Email Massal')
describe('mailing.mailing', 'action_put_in_queue', 'high', 'Memasukkan kiriman massal ini ke antrean supaya dikirim ke semua penerimanya.',
         undo='Klik “Batal” selama masih di antrean. Yang sudah terkirim tidak bisa ditarik.', check='Penerima, subjek, dan isinya.', confirm='Ya, Kirim Sekarang')
describe('mailing.mailing', 'action_schedule', 'medium', 'Menjadwalkan pengiriman, atau membuka isian jadwal bila waktunya belum diisi.',
         undo='Klik “Batal” selama belum terkirim.')
describe('mailing.mailing.schedule.date', 'action_schedule_date', 'medium', 'Menjadwalkan kiriman ini pada waktu yang dipilih.',
         undo='Klik “Batal” selama belum terkirim.')
describe('mailing.mailing', 'action_cancel', 'medium', 'Menarik kiriman dari antrean dan mengembalikannya ke draf.',
         effects=['Email yang sudah terkirim tetap sampai.'], undo='Klik “Kirim” atau “Jadwal” lagi.')
describe('mailing.mailing', 'action_send_winner_mailing', 'high', 'Menjadikan satu versi uji sebagai pemenang dan mengirimnya ke penerima lainnya.', undo=SENT, confirm='Ya, Kirim Versi Pemenang')
describe('mailing.mailing', 'action_select_as_winner', 'high', 'Menjadikan satu versi uji sebagai pemenang dan mengirimnya ke penerima lainnya.', undo=SENT, confirm='Ya, Kirim Versi Ini')
describe('mailing.mailing', 'copy', 'medium', 'Membuat salinan kiriman ini sebagai draf.', undo='Hapus salinannya.')
describe('mailing.filter', 'copy', 'medium', 'Membuat salinan saringan penerima ini.', undo='Hapus salinannya.')
describe('mailing.contact.import', 'action_import', 'medium', 'Menambahkan alamat email yang ditempel sebagai kontak di daftar yang dipilih.',
         undo='Arsipkan atau keluarkan kontaknya dari daftar.')

describe('survey.invite', 'action_invite', 'high', 'Mengirim undangan survei ke penerima yang diisi.', undo=SENT,
         opens='Jendela ini sudah menampilkan penerima dan pesannya')
describe('survey.survey', 'action_start_session', 'medium', 'Menyiapkan sesi langsung: satu pertanyaan per halaman, lalu membuka layar pengelolanya.',
         undo='Klik “Tutup Sesi Live”.')
describe('survey.survey', 'action_end_session', 'medium', 'Menutup sesi langsung dan menandai semua jawaban selesai.',
         effects=['Bila jawabannya diatur membuat lead, lead dibuat.'], undo='Tidak bisa dibatalkan. Mulai sesi baru bila perlu.')
describe('survey.survey', 'action_archive', 'medium', 'Menutup survei dan mengarsipkan lencana sertifikasinya.', undo='Klik “Buka kembali”.')
describe('survey.survey', 'action_unarchive', 'medium', 'Membuka lagi survei beserta lencana sertifikasinya.', undo='Klik “Tutup”.')
describe('survey.question', 'copy', 'medium', 'Membuat salinan pertanyaan beserta syarat tampilnya.', undo='Hapus salinannya.')

# ---------------------------------------------------------------------- proyek dan berbagi
describe(['portal.share', 'task.share.wizard'], 'action_send_mail', 'high', 'Mengirim email undangan berisi tautan ke dokumen ini.',
         effects=['Pembagiannya dicatat di riwayat dokumen.'], undo=SENT, opens='Jendela ini sudah menampilkan penerimanya')
describe('project.share.wizard', 'action_share_record', 'high', 'Membagikan proyek ke orang yang dipilih dan mengirim undangannya.',
         undo='Cabut aksesnya di pengaturan berbagi proyek; email yang terkirim tidak bisa ditarik.', opens='Jendela ini sudah menampilkan penerima dan aksesnya')
describe('project.task', 'action_project_sharing_toggle_assign', 'medium', 'Menugaskan tugas ini kepada Anda, atau melepaskannya.',
         undo='Klik tombol yang sama sekali lagi.')
describe('project.task', 'action_convert_to_task', 'medium', 'Menjadikan to-do ini tugas proyek.', undo='Lepaskan proyeknya dari tugas itu.')
describe('project.task', 'copy', 'medium', 'Membuat salinan tugas ini.', undo='Arsipkan atau hapus salinannya.')
describe('mail.activity.todo.create', 'create_todo_activity', 'medium', 'Membuat to-do beserta aktivitas pengingatnya.', undo='Arsipkan to-donya.')
describe('project.template.create.wizard', 'create_project_from_template', 'medium', 'Membuat proyek baru dari templat ini.', undo='Arsipkan proyeknya.')
describe('project.project.stage.delete.wizard', 'action_archive', 'high', 'Mengarsipkan tahap ini beserta semua proyek di dalamnya.',
         undo='Kembalikan tahap dan proyeknya dari daftar yang diarsipkan.', opens='Jendela ini sendiri konfirmasinya')
describe('project.task.type.delete.wizard', 'action_archive', 'high', 'Mengarsipkan tahap ini beserta tugas di dalamnya.',
         undo='Kembalikan tahap dan tugasnya dari daftar yang diarsipkan.', opens='Jendela ini sendiri meminta keputusannya')
describe(['project.project.stage.delete.wizard', 'project.task.type.delete.wizard'], 'action_unlink', 'critical', 'Menghapus tahap ini untuk seterusnya.',
         undo='Tidak bisa dikembalikan.', opens='Jendela ini sendiri konfirmasi penghapusannya')

# ---------------------------------------------------------------------- pengaturan dan teknis
describe('res.users', 'action_reset_password', 'high', 'Mengirim email berisi tautan untuk membuat atau mengganti kata sandi.',
         undo=SENT, check='Alamat emailnya.', confirm='Ya, Kirim Tautan Kata Sandi')
describe('res.users', 'action_totp_invite', 'medium', 'Mengirim email ajakan menyalakan autentikasi dua faktor.',
         effects=['Yang sudah menyalakannya tidak dikirimi.'], undo=SENT)
describe('change.password.wizard', 'change_password_button', 'medium', 'Mengganti kata sandi pengguna yang diisi.',
         effects=['Pengguna itu harus masuk lagi di perangkat lain.'], undo='Ganti lagi kata sandinya.')
describe('change.password.own', 'change_password', 'medium', 'Mengganti kata sandi Anda.',
         effects=['Perangkat lain harus masuk lagi.'], undo='Ganti lagi kata sandinya.')
describe('res.session', 'revoke', 'medium', 'Mengeluarkan perangkat ini dari akun.', undo='Masuk lagi di perangkat itu.')
describe('res.users.apikeys.description', 'make_key', 'medium', 'Membuat kunci API dan menampilkannya satu kali.',
         effects=['Salin sekarang; kuncinya tidak bisa dilihat lagi.'], undo='Klik “Hapus API key.” di profil Anda.')
describe('res.users.apikeys', 'remove', 'high', 'Menghapus kunci API ini.',
         effects=['Sambungan yang memakainya berhenti bekerja.'], undo='Tidak bisa dikembalikan. Buat kunci baru.', confirm='Ya, Hapus Kunci API')
describe('res.config.settings', 'execute', 'medium', 'Menyimpan pengaturan.',
         effects=['Modul yang baru dicentang dipasang; yang dilepas centangnya ditanyakan dulu.'], undo='Ubah lagi pengaturannya.')
describe('res.config', 'action_next', 'medium', 'Menerapkan isian ini lalu lanjut ke langkah berikutnya.', undo='Ubah lagi pengaturannya.')
describe('ir.cron', 'method_direct_trigger', 'high', 'Menjalankan tugas otomatis ini sekarang, seperti bila jadwalnya tiba.',
         effects=['Apa pun yang biasa dilakukannya, termasuk mengirim pesan, langsung terjadi.'], undo='Tidak bisa dibatalkan.',
         confirm='Ya, Jalankan Sekarang')
describe('ir.actions.server', 'run', 'high', 'Menjalankan tindakan server ini sekarang.', undo='Tidak bisa dibatalkan.',
         check='Isi tindakannya.', confirm='Ya, Jalankan Tindakan')
describe('ir.actions.server', 'create_action', 'medium', 'Menambahkan tindakan ini ke menu Tindakan modelnya.', undo='Klik “Hapus Action Kontekstual”.')
describe('ir.actions.server', 'unlink_action', 'medium', 'Mencabut tindakan ini dari menu Tindakan.', undo='Klik “Buat Tindakan Kontekstual”.')
describe('ir.actions.report', 'create_action', 'medium', 'Menambahkan laporan ini ke menu Cetak.', undo='Klik “Hapus dari menu \'Cetak\'”.')
describe('ir.actions.report', 'unlink_action', 'medium', 'Mencabut laporan ini dari menu Cetak.', undo='Klik “Tambahkan ke menu \'Cetak\'”.')
describe('server.action.history.wizard', 'restore_revision', 'medium', 'Mengganti kode tindakan ini dengan versi lama yang dipilih.',
         undo='Pulihkan versi yang lebih baru dari riwayat yang sama.')
describe('reset.view.arch.wizard', 'reset_view_button', 'high', 'Mengganti isi tampilan ini dengan versi pembanding yang dipilih.',
         undo='Perubahan yang ditimpa bisa hilang.', opens='Jendela ini sudah menampilkan perbedaannya')
describe('ir.access', 'customize', 'medium', 'Menyiapkan salinan aturan akses bawaan untuk diubah.',
         effects=['Aturan bawaannya dinonaktifkan.'], undo='Aktifkan lagi aturan bawaannya dan hapus salinannya.')
describe('wizard.ir.model.menu.create', 'menu_create', 'medium', 'Membuat menu baru yang membuka data ini.', undo='Hapus menunya di pengaturan menu.')
describe('base.enable.profiling.wizard', 'submit', 'medium', 'Mengizinkan perekaman kinerja sampai waktu yang dipilih.', undo='Ubah lagi batas waktunya.')
describe('ir.actions.todo', 'action_launch', 'low', 'Menandai langkah ini selesai lalu membuka layarnya.')
describe('ir.actions.todo', 'action_open', 'low', 'Menandai langkah ini perlu dikerjakan lagi.')
describe('base.language.import', 'import_lang', 'medium', 'Mengimpor terjemahan dari berkas dan menyalakan bahasanya.',
         effects=['Bila “timpa” dicentang, terjemahan yang ada diganti.'], undo='Impor lagi berkas yang benar.')
describe('ir.module.module', 'button_immediate_install', 'high', 'Memasang modul ini beserta modul yang dibutuhkannya, untuk semua pengguna.',
         undo='Bisa dicopot lewat “Uninstal”, tetapi data modulnya ikut terhapus.', confirm='Ya, Pasang Modul')
describe('ir.module.module', 'button_immediate_upgrade', 'high', 'Memperbarui modul ini sekarang untuk semua pengguna.',
         undo='Tidak bisa dibatalkan. Pastikan cadangan data tersedia.', confirm='Ya, Perbarui Modul')
describe('base.module.upgrade', 'upgrade_module', 'high', 'Menjalankan pemasangan dan pembaruan modul yang sedang menunggu.',
         undo='Tidak bisa dibatalkan.', opens='Jendela ini sudah menampilkan modul yang akan diproses')
describe('base.module.upgrade', 'upgrade_module_cancel', 'medium', 'Membatalkan jadwal pasang, perbarui, dan copot modul yang menunggu.',
         undo='Jadwalkan lagi dari daftar aplikasi.')
describe('base.module.update', 'update_module', 'low', 'Membaca ulang daftar modul yang tersedia di server.')
describe('base.module.uninstall', 'action_uninstall', 'critical', 'Mencopot modul ini beserta yang bergantung padanya, termasuk datanya.',
         undo='Tidak bisa dikembalikan kecuali dari cadangan.', opens='Jendela ini sudah menampilkan apa saja yang ikut terhapus')
describe('ir.demo', 'install_demo', 'critical', 'Mengisi basis data ini dengan data contoh.',
         undo='Tidak bisa dibatalkan.', opens='Jendela ini sudah memperingatkan risikonya')

# ---------------------------------------------------------------------- gabung kontak (bawaan)
MERGED = 'Kontak yang digabung dihapus. Tidak bisa dipisahkan lagi.'
describe('base.partner.merge.automatic.wizard', 'action_merge', 'critical', 'Menggabungkan kontak terpilih menjadi satu.',
         effects=['Data yang terkait dipindahkan ke kontak tujuan.'], undo=MERGED, opens='Jendela ini sudah menampilkan kontak yang akan digabung')
describe('base.partner.merge.automatic.wizard', 'action_start_automatic_process', 'critical', 'Menggabungkan semua kelompok kontak kembar tanpa diperiksa satu per satu.',
         effects=['Data yang terkait dipindahkan ke kontak tujuan.'], undo=MERGED, confirm='Ya, Gabungkan Otomatis')
describe('base.partner.merge.automatic.wizard', 'action_update_all_process', 'critical', 'Menggabungkan otomatis semua kontak dengan NPWP, email, dan nama sama.',
         undo=MERGED, confirm='Ya, Gabungkan Semua')
describe('base.partner.merge.automatic.wizard', 'action_start_manual_process', 'low', 'Mencari kelompok kontak kembar untuk diperiksa satu per satu.')
describe('base.partner.merge.automatic.wizard', 'action_skip', 'medium', 'Melewati kelompok ini tanpa menggabungkannya.', undo='Cari lagi kontak kembar.')

# ---------------------------------------------------------------------- menu Tindakan
def same(model, xmlid, method):
    """Menu Tindakan yang menjalankan tombol yang sudah dijelaskan memakai penjelasan, fakta, dan syarat yang sama."""
    for table in (ACTIONS, ADDED, FACTS, ASKS):
        if (model, method) in table:
            table[model, xmlid] = table[model, method]


describe('res.partner', 'clickerp_partner_dedupe.action_server_dedupe_backfill', 'low', 'Menghitung ulang data pencari kontak kembar untuk semua kontak.')
describe('account.move', 'account_edi_ubl_cii.action_group_ungroup_lines_by_tax', 'medium', 'Menggabungkan baris tagihan impor per pajak, atau mengurainya lagi.',
         undo='Jalankan tindakan yang sama sekali lagi.')
describe('account.move', 'account.action_move_block_payment', 'medium', 'Menahan pembayaran faktur ini, atau melepas tahanannya.',
         undo='Jalankan tindakan yang sama sekali lagi.')
describe('account.move', 'account.action_move_switch_move_type', 'medium', 'Mengubah dokumen draf dari faktur menjadi nota kredit, atau sebaliknya.',
         effects=['Nomor drafnya dikosongkan.'], undo='Jalankan tindakan yang sama sekali lagi.')
describe('account.move', 'account.action_validate_account_moves', 'high', 'Merekam semua entri draf terpilih ke pembukuan.',
         effects=['Yang perlu dikonfirmasi ditampilkan dulu di jendela terpisah.'],
         undo='“Reset ke Draft” selama tanggalnya belum dikunci.', confirm='Ya, Rekam Entri')
describe('account.move', 'l10n_id.action_fetch_qris_status', 'medium', 'Memeriksa apakah faktur sudah dibayar lewat QRIS.',
         effects=['Yang sudah dibayar langsung dicatat pembayarannya.'], undo='Pembayaran yang tercatat bisa dikembalikan ke draf.')
describe('account.move', 'l10n_id_efaktur_coretax.dowload_efaktur_action', 'medium', 'Mengunduh berkas e-Faktur untuk faktur terpilih.',
         effects=['Bila belum ada, dokumen e-Faktur dibuat lebih dulu.'], undo='Dokumennya bisa dibuat ulang setelah datanya diperbaiki.')
same('account.move', 'account.accountant_reset_to_draft_entries_action', 'button_draft')

describe('account.move.line', 'account.action_account_unreconcile', 'high', 'Melepas pencocokan item terpilih beserta semua pasangannya.',
         undo='Cocokkan lagi item-itemnya.', confirm='Ya, Batalkan Rekonsiliasi')
describe('account.move.line', 'clickerp_bank_reconcile.action_clickerp_reconcile_lines', 'high', 'Mencocokkan item jurnal terpilih satu sama lain.',
         effects=['Bila jumlahnya tidak sama, selisihnya tetap terbuka.', 'Ditolak bila pembayaran tagihannya sedang ditahan.'],
         undo='Pilih “Batalkan Rekonsiliasi” di menu Tindakan.', confirm='Ya, Rekonsiliasi')
describe('account.move.line', 'clickerp_account_asset.action_clickerp_create_asset_from_lines', 'medium', 'Membuat aset dari item jurnal debit terpilih.',
         undo='Batalkan asetnya.')
describe('account.account', 'account.action_unmerge_accounts', 'high', 'Memisahkan akun gabungan kembali menjadi satu akun per perusahaan.',
         undo='Gabungkan lagi akunnya.', opens='Aplikasi meminta konfirmasi sendiri sebelum memisahkan')
same('account.payment', 'account.action_account_confirm_payments', 'action_post')
same('account.payment', 'account.action_mark_payment_as_reconciled', 'action_validate')
describe('account.payment', 'clickerp_payment_batch.action_clickerp_create_batch_server', 'medium', 'Mengumpulkan pembayaran terpilih menjadi satu batch.',
         undo='Keluarkan pembayarannya dari batch.')
describe('payment.transaction', 'payment.action_confirm_payment_transaction', 'high', 'Menandai transaksi berhasil secara manual dan memprosesnya.',
         undo='Tidak bisa dibatalkan.', check='Uangnya benar-benar sudah diterima.', confirm='Ya, Tandai Berhasil')

describe('purchase.order', 'purchase.action_merger', 'critical', 'Menggabungkan permintaan harga yang sejenis ke yang paling lama.',
         effects=['Barisnya dipindahkan dan permintaan harga lainnya dibatalkan.'], undo='Tidak bisa dipisahkan lagi.', confirm='Ya, Gabungkan RFQ')
same('purchase.order', 'purchase.action_confirm_rfqs', 'button_confirm')
same('sale.order', 'sale.model_sale_order_action_quotation_confirm', 'action_confirm')
describe('sale.order', 'sale.model_sale_order_action_quotation_sent', 'medium', 'Menandai penawaran draf sudah terkirim, tanpa mengirim apa pun.',
         undo='Klik “Batal”, lalu “Tetapkan jadi Penawaran”.')
describe('sale.order', 'sale.model_sale_order_action_close_invoicing', 'medium', 'Menutup penagihan pesanan ini walau belum seluruhnya difakturkan.',
         undo='Klik “Buka Ulang Faktur”.')
describe('sale.order', 'sale_management.model_sale_order_action_create_quotation_template', 'medium', 'Membuat templat penawaran dari isi pesanan ini.',
         undo='Arsipkan templatnya.')
describe('purchase.bill.line.match', 'purchase.action_unmatch_lines', 'medium', 'Melepas kaitan baris tagihan dari baris PO.', undo='Cocokkan lagi barisnya.')

same('stock.picking', 'stock.action_unreserve_picking', 'do_unreserve')
same('stock.picking', 'stock.action_validate_picking', 'button_validate')
describe('stock.picking.batch', 'stock.action_unreserve_batch_picking', 'medium', 'Melepas stok yang ditahan untuk semua transfer di batch ini.',
         undo='Reservasi lagi transfernya selama stoknya masih ada.')
describe('stock.picking.batch', 'stock.action_merge_batch_picking', 'critical', 'Menggabungkan batch terpilih menjadi satu.',
         effects=['Batch lainnya dihapus setelah isinya dipindahkan.'], undo='Tidak bisa dipisahkan lagi.', confirm='Ya, Gabungkan Batch')
describe('stock.picking', 'stock.stock_split_picking', 'medium', 'Memisahkan sisa yang belum diproses ke transfer susulan.',
         undo='Batalkan transfer susulannya, lalu betulkan transfer ini.')
describe('stock.quant', 'stock.action_view_set_quants_tree', 'medium', 'Mengisi hitungan dengan jumlah yang tercatat; stok belum berubah.',
         undo='Kosongkan atau ubah hitungannya sebelum diterapkan.')
describe('stock.quant', 'stock.action_view_set_to_zero_quants_tree', 'high', 'Mengisi hitungan baris terpilih dengan nol.',
         effects=['Di laporan stok, penyesuaiannya langsung diterapkan dan stoknya berubah.'],
         undo='Bila sudah diterapkan, buat penyesuaian stok lagi.', confirm='Ya, Isi Nol')
describe('stock.move.line', 'stock.action_revert_move_line', 'high', 'Membalik penyesuaian stok atau pembuangan yang dipilih.',
         effects=['Stoknya langsung berpindah kembali.', 'Baris selain penyesuaian dan pembuangan dilewati.'],
         undo='Buat penyesuaian stok lagi.', confirm='Ya, Balikkan Pergerakan')

same('mrp.production', 'mrp.action_production_order_confirm', 'action_confirm')
same('mrp.production', 'mrp.action_production_order_mark_done', 'button_mark_done')
same('mrp.production', 'mrp.mrp_production_action_reserve', 'action_assign')
same('mrp.production', 'mrp.action_plan_at_date', 'button_plan')
describe('mrp.production', 'mrp.mrp_production_action_unreserve_tree', 'medium', 'Melepas stok komponen yang ditahan untuk produksi ini.',
         undo='Pilih “Reservasi” di menu Tindakan selama stoknya masih ada.')
describe('mrp.production', 'mrp.action_production_order_merge', 'critical', 'Menggabungkan produksi terpilih menjadi satu perintah baru.',
         effects=['Perintah produksi asalnya dibatalkan.'], undo='Tidak bisa dipisahkan kembali seperti semula.', confirm='Ya, Gabungkan Produksi')
describe('mrp.production', 'mrp.action_production_order_split', 'medium', 'Memecah perintah produksi menjadi beberapa bagian.',
         effects=['Bila produksinya sedang berjalan, sisanya langsung menjadi perintah susulan.'], undo='Gabungkan lagi lewat “Gabung” bila masih bisa.')
describe('mrp.production', 'mrp.action_production_order_lock_unlock', 'medium', 'Mengunci produksi, atau membuka kuncinya supaya bisa diubah.',
         undo='Jalankan tindakan yang sama sekali lagi.')
same('mrp.workorder', 'mrp.action_start_workorders', 'button_start')
same('mrp.workorder', 'mrp.action_pause_workorders', 'button_pending')
same('mrp.workorder', 'mrp.action_mark_as_done_workorders', 'button_finish')
describe('mrp.workorder', 'mrp.action_plan_workorders', 'medium', 'Menjadwalkan operasi ini di pusat kerjanya.', undo='Pilih “Batalkan rencana”.')
describe('mrp.workorder', 'mrp.action_unplan_workorders', 'medium', 'Menghapus jadwal operasi ini dari pusat kerja.', undo='Pilih “Rencana” lagi.')
describe('repair.order', 'repair.action_unreserve', 'medium', 'Melepas stok komponen yang ditahan untuk perbaikan ini.',
         undo='Reservasi lagi selama stoknya masih ada.')
describe('product.template', 'mrp_account.action_compute_price_bom_template', 'high', 'Mengganti harga pokok produk dengan hitungan dari resepnya.',
         effects=['Produk tanpa resep dilewati.'], undo='Tidak ada tombol pembatal. Ketik lagi harga pokok lamanya.', confirm='Ya, Ganti Harga Pokok')
describe('product.product', 'mrp_account.action_compute_price_bom_product', 'high', 'Mengganti harga pokok produk dengan hitungan dari resepnya.',
         effects=['Produk tanpa resep dilewati.'], undo='Tidak ada tombol pembatal. Ketik lagi harga pokok lamanya.', confirm='Ya, Ganti Harga Pokok')

describe('privacy.lookup.wizard.line', 'privacy_lookup.ir_actions_server_archive_all', 'medium', 'Mengarsipkan data terpilih yang ditemukan.',
         undo='Aktifkan lagi datanya.')
describe('privacy.lookup.wizard.line', 'privacy_lookup.ir_actions_server_unlink_all', 'critical', 'Menghapus data terpilih yang ditemukan untuk seterusnya.',
         undo='Tidak bisa dikembalikan.', confirm='Ya, Hapus Data Terpilih')

describe('res.partner', 'partner_autocomplete.model_res_partner_enrich', 'medium', 'Melengkapi data perusahaan dari layanan luar.',
         effects=['Layanan ini memakai kredit berbayar.'], undo='Betulkan datanya di kontak.')
describe('crm.lead', 'crm_iap_enrich.action_enrich_mail', 'medium', 'Melengkapi data lead dari domain emailnya lewat layanan luar.',
         effects=['Layanan ini memakai kredit berbayar.'], undo='Betulkan datanya di lead.')
describe('sms.sms', 'sms.ir_actions_server_sms_sms_resend', 'high', 'Mengirim ulang SMS terpilih yang gagal.', undo=SENT, confirm='Ya, Kirim Ulang SMS')
describe('res.partner', 'clickerp_account_followup.action_clickerp_followup_process', 'high', 'Menjalankan tingkat tindak lanjut bagi pelanggan yang menunggak.',
         effects=['Bila tingkatnya berkirim email, suratnya masuk antrean kirim.', 'Catatan dan aktivitas penagihan bisa dibuat.'],
         undo='Email yang terkirim tidak bisa ditarik.', confirm='Ya, Proses Tindak Lanjut')

describe('project.task', 'project.action_server_convert_to_template', 'medium', 'Menjadikan tugas ini templat.',
         effects=['Peran pada tugasnya dikosongkan.'], undo='Jalankan tindakan yang sama lalu konfirmasikan.')
describe('project.project', 'project.action_server_convert_project_to_template', 'medium', 'Menjadikan proyek ini templat, atau proyek biasa lagi.',
         undo='Jalankan tindakan yang sama sekali lagi.')

describe('res.users', 'auth_signup.action_send_password_reset_instructions', 'high', 'Mengirim email tautan ganti kata sandi ke pengguna terpilih.',
         undo=SENT, confirm='Ya, Kirim Tautan Kata Sandi')
same('res.users', 'auth_totp_mail.action_invite_totp', 'action_totp_invite')
describe('res.users', 'auth_totp.action_disable_totp', 'high', 'Mematikan autentikasi dua faktor pengguna terpilih.',
         effects=['Akunnya hanya dilindungi kata sandi.'], undo='Pengguna itu harus menyalakannya lagi dari profilnya.',
         confirm='Ya, Matikan Dua Faktor')
describe('clickerp.anomaly', 'clickerp_ai_native.action_anomaly_scan', 'low', 'Memeriksa data sekarang untuk mencari kejanggalan baru.')
describe('clickerp.change.log', 'clickerp_change_log.action_change_restart', 'medium', 'Memulai salinan Log Perubahan yang baru dari isi basis data saat ini.',
         effects=['Salinan lama tetap disimpan dan kejadiannya dicatat.'], undo='Tidak ada tombol pembatal; salinan lamanya masih ada di server.')
describe('ir.profile.query', 'base.ir_profile_query_action_explain', 'low', 'Menganalisis lamanya kueri yang dipilih.')
describe('hr.payslip', 'clickerp_payroll.server_action_payslip_offcycle', 'medium', 'Mengeluarkan slip draf terpilih dari periode gajinya.',
         undo='Masukkan lagi slipnya ke periode gaji.')
describe('hr.payslip.run', 'clickerp_roles.action_server_payslip_run_batch', 'high', 'Membuat dan merekam pembayaran gaji bersih, lalu mengumpulkannya dalam satu batch.',
         effects=['Uangnya belum dikirim ke bank oleh aplikasi.'],
         undo='Batalkan pembayaran dan batchnya lewat Akuntansi.', check='Jumlah slip dan rekening pembayarnya.', confirm='Ya, Buat Pembayaran Gaji')
describe('purchase.order', 'clickerp_roles.action_server_request_approval_po', 'medium', 'Mengajukan dokumen terpilih ke penyetuju.',
         effects=['Yang tidak perlu disetujui dilewati.'], undo='Klik “Batalkan” di halaman permintaannya.')
describe('account.batch.payment', 'clickerp_roles.action_server_request_approval_batch', 'medium', 'Mengajukan dokumen terpilih ke penyetuju.',
         effects=['Yang tidak perlu disetujui dilewati.'], undo='Klik “Batalkan” di halaman permintaannya.')
describe('hr.payslip.run', 'clickerp_roles.action_server_request_approval_run', 'medium', 'Mengajukan dokumen terpilih ke penyetuju.',
         effects=['Yang tidak perlu disetujui dilewati.'], undo='Klik “Batalkan” di halaman permintaannya.')
describe('clickerp.eco', 'clickerp_roles.action_server_request_approval_eco', 'medium', 'Mengajukan dokumen terpilih ke penyetuju.',
         effects=['Yang tidak perlu disetujui dilewati.'], undo='Klik “Batalkan” di halaman permintaannya.')
same('hr.payslip', 'clickerp_payroll.server_action_payslip_compute', 'action_compute_sheet')
same('hr.payslip', 'clickerp_payroll.server_action_payslip_validate', 'action_validate')
same('hr.appraisal', 'clickerp_appraisals.server_action_confirm', 'action_confirm')
same('hr.appraisal', 'clickerp_appraisals.server_action_done', 'action_done')
same('hr.appraisal', 'clickerp_appraisals.server_action_reset', 'action_reset')
same('res.partner', 'clickerp_customer_protection.action_keep_owner_many', 'action_keep_owner')
same('hr.employee', 'clickerp_hcm.action_onboarding_create', 'action_hcm_onboarding')
same('hr.attendance', 'hr_attendance.action_attendance_validate', 'action_validate')
same('hr.attendance', 'hr_attendance.action_attendance_refuse', 'action_refuse')
same('hr.attendance', 'hr_attendance.action_attendance_reset_to_draft', 'action_reset_to_draft')


# ---------------------------------------------------------------------- kapan ditanyakan
@asks_when('hr.employee', 'action_toggle_primary_bank_account_trust')
def _(employees):
    return not employees.primary_bank_account_id.allow_out_payment


# ---------------------------------------------------------------------- fakta


@facts('calendar.event', 'action_confirm')
def _(events):
    count = len(events.attendee_ids)
    return [events.env._('%s peserta.', count)] if count else []


# ---------------------------------------------------------------------- aktivitas, pesan, dan pengeluaran
describe('mail.activity', 'unlink', 'medium', 'Menghapus aktivitas ini tanpa menandainya selesai.', undo='Jadwalkan aktivitas baru bila masih diperlukan.')
describe('mail.compose.message', 'action_send_mail', 'high', 'Mengirim pesan ini ke semua penerima yang tertulis.', undo='Pesan yang sudah terkirim tidak bisa ditarik.',
         check='Penerima, isi, dan lampirannya.', opens='Jendela tulis pesan yang menampilkan penerima dan isinya.')
describe('mail.compose.message', 'action_schedule_message', 'medium', 'Menjadwalkan pesan ini supaya terkirim sendiri pada waktu yang dipilih.', undo='Batalkan pesan terjadwalnya di riwayat dokumen sebelum waktunya.')
describe('hr.expense', 'action_submit', 'medium', 'Mengajukan pengeluaran ini ke penyetujunya.',
         effects=['Bila belum ada penyetuju, penyetuju bawaannya diisikan.', 'Pengeluaran yang tidak memerlukan penyetuju langsung disetujui.'], undo='Klik “Reset ke Draft” selama belum disetujui.',
         check='Bukti dan jumlahnya sudah benar.')
