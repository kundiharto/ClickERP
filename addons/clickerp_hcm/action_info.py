"""Penjelasan tombol data karyawan, masuk kerja, keluar kerja, aset, dan rekening."""
from odoo.tools import format_date

from odoo.addons.clickerp_guide.action_info import adds, describe, facts

# ---------------------------------------------------------------------- karyawan dan dokumen
describe('hr.employee', 'action_hcm_onboarding', 'low', 'Membuka daftar langkah masuk kerja karyawan ini; daftarnya dibuat bila belum ada.')
describe('hcm.document', 'action_open_medical', 'low', 'Mengunduh berkas ini; pembukaan dokumen medis dicatat di riwayat akses.')
describe('hcm.document', 'action_renew', 'medium', 'Membuat versi baru dokumen ini untuk perpanjangan.',
         effects=['Versi lama tetap tersimpan dengan status Diganti.'],
         undo='Tidak ada tombol untuk kembali ke versi lama. Isi versi barunya dengan benar.')
describe('hcm.pay.setup', 'action_save', 'medium', 'Menyimpan data gaji karyawan yang diisi di jendela ini.',
         effects=['Bila rekeningnya diisi, perubahan rekening diajukan.'],
         undo='Ubah lagi dari data karyawan.')

# ---------------------------------------------------------------------- rekening
describe('hcm.bank.change', 'action_submit', 'medium', 'Mengajukan perubahan rekening gaji ini.',
         effects=['Bila persetujuan orang kedua tidak diwajibkan, rekeningnya langsung berlaku.', 'Bila diwajibkan, penyetuju mendapat tugas memeriksanya.'],
         undo='Tidak bisa ditarik. Bila keliru, minta ditolak atau ajukan perubahan baru.')
describe('hcm.bank.change', 'action_approve', 'high', 'Menyetujui perubahan sehingga rekening gaji karyawan diganti dengan yang baru.',
         effects=['Rekening lama tidak lagi dipakai untuk gaji.', 'Karyawan dan pengaju yang punya akun diberi tahu.'],
         undo='Tidak bisa dibatalkan. Ajukan perubahan rekening baru.',
         check='Rekening barunya sudah dicocokkan dengan pemiliknya.', confirm='Ya, Ganti Rekening Gaji')
describe('hcm.bank.change', 'action_reject', 'medium', 'Menolak perubahan rekening ini dengan alasan yang sudah ditulis.',
         effects=['Rekening lama tetap dipakai.', 'Karyawan dan pengaju yang punya akun diberi tahu alasannya.'],
         undo='Tidak bisa dibuka lagi. Ajukan perubahan baru.')


@facts('hcm.bank.change', 'action_approve')
def _(changes):
    return [changes.env._('%(name)s: rekening gaji pindah ke %(bank)s.', name=c.employee_id.name, bank=c.bank_name) for c in changes[:3]]


# ---------------------------------------------------------------------- aset
describe('hcm.asset.handover', 'action_return', 'medium', 'Mencatat aset ini sudah dikembalikan, atau hilang bila kondisinya Hilang.',
         effects=['Aset tidak lagi tercatat dipegang karyawan ini.'],
         undo='Tidak bisa dibatalkan. Buat serah terima baru bila asetnya masih dipegang.')
describe('hcm.asset.handover', 'action_waive', 'high', 'Melepas kewajiban karyawan untuk mengembalikan aset ini.',
         effects=['Aset tidak lagi tercatat dipegang karyawan ini.', 'Alasannya dicatat di riwayat akses.'],
         undo='Tidak bisa dibatalkan.', confirm='Ya, Lepas Kewajiban')


@facts('hcm.asset.handover', 'action_waive')
def _(handovers):
    return [handovers.env._('%(asset)s, dipegang %(name)s.', asset=h.equipment_id.name, name=h.employee_id.name) for h in handovers[:3]]


# ---------------------------------------------------------------------- masuk kerja
describe('hcm.onboarding', 'action_finish', 'medium', 'Menyelesaikan proses masuk kerja ini setelah semua langkahnya beres.',
         effects=['Bila karyawan tetap dan masa percobaan dipakai, tanggal akhirnya diisi bila masih kosong.'],
         undo='Klik “Buka Lagi”.')
describe('hcm.onboarding', 'action_cancel', 'high', 'Membatalkan proses masuk kerja ini.',
         effects=['Bila karyawannya belum mulai bekerja, tanggal kontraknya dikosongkan supaya tidak ikut digaji.'],
         undo='Klik “Buka Lagi”. Tanggal kontrak yang dikosongkan harus diisi ulang.', confirm='Ya, Batalkan Masuk Kerja')
describe('hcm.onboarding', 'action_reopen', 'medium', 'Membuka lagi proses masuk kerja yang sudah selesai atau dibatalkan.',
         undo='Klik “Selesaikan” atau “Batalkan”.')
describe('hcm.onboarding.line', 'action_done', 'medium', 'Menandai langkah ini sudah dikerjakan, atas nama Anda.',
         undo='Klik “Urungkan”.')
describe('hcm.onboarding.line', 'action_undo', 'medium', 'Menghapus tanda selesai atau dilewati pada langkah ini.',
         undo='Klik “Tandai Selesai” lagi.')

# ---------------------------------------------------------------------- keluar kerja
describe('hcm.offboarding', 'action_scan', 'low', 'Menghitung ulang pekerjaan yang masih atas nama karyawan ini.',
         effects=['Keputusan dan penerima yang sudah dipilih tetap tersimpan.'])
describe('hcm.offboarding', 'action_schedule', 'high', 'Menjadwalkan karyawan ini keluar pada hari terakhirnya.',
         effects=['Aset yang masih dipegang harus kembali paling lambat hari terakhirnya.',
                  'Bila harinya sudah tiba, akses dan data karyawannya langsung ditutup.'],
         undo='Klik “Batalkan” selama ia belum keluar. Pekerjaan yang sudah dialihkan tidak dikembalikan.',
         confirm='Ya, Jadwalkan Keluar')
describe('hcm.offboarding', 'action_finish_late', 'high', 'Mengalihkan sisa pekerjaan karyawan yang sudah keluar, lalu menyelesaikan prosesnya.',
         effects=['Yang ditandai Dibiarkan tidak disentuh.', 'Bila ada yang tidak bisa dialihkan, prosesnya belum diselesaikan.'],
         undo='Tidak bisa dibatalkan sekaligus. Pekerjaan yang pindah diatur lagi satu per satu.',
         confirm='Ya, Alihkan dan Selesaikan')
describe('hcm.offboarding', 'action_transfer_all', 'high', 'Mengalihkan semua pekerjaan yang belum diputuskan kepada penerimanya.',
         effects=['Penerima yang punya akun aktif mendapat tugas berisi ringkasannya.'],
         undo='Tidak bisa dibatalkan sekaligus. Pekerjaan yang pindah diatur lagi satu per satu.',
         check='Penerima tiap baris sudah benar.', confirm='Ya, Alihkan Semua')
describe('hcm.offboarding', 'action_cancel', 'medium', 'Membatalkan rencana keluar karyawan ini.',
         effects=['Jadwal keluarnya dan batas kembali asetnya dihapus.', 'Pekerjaan yang sudah dialihkan tidak dikembalikan.',
                  'Hitungan hak akhirnya, bila ada, ikut dibatalkan.'],
         undo='Tidak bisa diaktifkan lagi. Buat proses keluar baru.', confirm='Ya, Batalkan Rencana Keluar')
describe('hcm.offboarding.impact', 'action_transfer', 'medium', 'Mengalihkan pekerjaan di baris ini kepada penerimanya.',
         effects=['Penerima yang punya akun aktif mendapat tugas berisi ringkasannya.'],
         undo='Tidak ada tombol untuk mengembalikannya. Atur lagi di datanya masing-masing.')
describe('hcm.offboarding.impact', 'action_keep', 'medium', 'Menandai pekerjaan di baris ini dibiarkan atas nama karyawan yang keluar.',
         undo='Tidak ada tombol untuk mengubah keputusan ini.')


@facts('hcm.offboarding', 'action_schedule', 'action_finish_late', 'action_transfer_all')
def _(records):
    env = records.env
    lines = []
    for record in records[:2]:
        if record.last_day:
            lines.append(env._('%(name)s, hari terakhir %(date)s.', name=record.employee_id.name, date=format_date(env, record.last_day)))
        lines.append(env._('%(work)s jenis pekerjaan belum diputuskan, %(assets)s aset belum kembali.', work=record.open_impacts, assets=record.open_assets))
    return lines


# ---------------------------------------------------------------------- pengaturan
describe('hcm.policy', 'action_activate_vault', 'critical', 'Menyandikan data pribadi karyawan, atau memindahkannya ke kunci terbaru.',
         effects=['Tanpa kuncinya, data itu tidak bisa dibuka lagi.'],
         undo='Tidak bisa dibatalkan.',
         check='Salinan kuncinya sudah disimpan terpisah dari cadangan database.', confirm='Ya, Sandikan Data Pribadi')


# ---------------------------------------------------------------------- akibat tambahan pada tombol bawaan
adds('hr.employee.departure', 'action_register', 'Aset yang belum diserahkan tetap tercatat pada pemegangnya.')

describe('hr.employee', 'action_send_invitation', 'medium', 'Membuat akun untuk karyawan ini bila belum ada, lalu mengirim undangan masuk ke emailnya.',
         undo='Undangannya tidak bisa ditarik. Arsipkan akunnya bila tidak jadi dipakai.', check='Alamat email kerjanya benar.')
