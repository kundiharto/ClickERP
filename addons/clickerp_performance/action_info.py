"""Penjelasan tombol kinerja: coaching, batas waktu, hasil, target, dan profil KPI."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('hr.appraisal', 'action_attach_kpi', 'medium', 'Mengaitkan hasil kinerja terbaru karyawan ke penilaian ini.',
         effects=['Hasil yang sudah terkunci didahulukan.'],
         undo='Pilih hasil lain di penilaiannya.')
describe('clickerp.coaching.note', 'action_done', 'medium', 'Menandai catatan coaching ini selesai.', undo='Klik “Buka Lagi”.')
describe('clickerp.coaching.note', 'action_reopen', 'medium', 'Membuka lagi catatan coaching ini.', undo='Klik “Selesai”.')
describe('clickerp.omni.sync', 'action_sync', 'low', 'Menarik angka terbaru dari sumber metrik sekarang juga.')
describe('clickerp.sla.policy', 'action_new_version', 'medium', 'Membuka draf versi kebijakan; dibuat dari versi berlaku bila belum ada.',
         undo='Hapus drafnya bila tidak jadi.')
describe('clickerp.kpi.profile', 'action_new_version', 'medium', 'Membuka draf versi profil; dibuat dari versi berlaku bila belum ada.',
         undo='Hapus drafnya bila tidak jadi.')
describe('clickerp.sla.policy.version', 'action_activate', 'high', 'Memberlakukan versi ini sekarang dan memensiunkan versi yang berlaku.',
         effects=['Pekerjaan baru memakai aturan ini; yang sudah berjalan tetap memakai versi lama.'],
         undo='Tidak bisa dibatalkan. Buat versi baru untuk mengoreksinya.', confirm='Ya, Aktifkan Versi Ini')
describe('clickerp.kpi.profile.version', 'action_submit', 'medium', 'Mengajukan versi profil ini untuk disetujui.',
         undo='Klik “Kembalikan ke Draf” selama belum disetujui.')
describe('clickerp.kpi.profile.version', 'action_back_to_draft', 'medium', 'Mengembalikan versi yang diajukan ke draf.',
         undo='Klik “Ajukan” lagi.')
describe('clickerp.kpi.profile.version', 'action_approve', 'high', 'Menyetujui bobot dan batas ini dan memberlakukannya mulai hari ini.',
         effects=['Versi lama dipensiunkan.', 'Periode berjalan tetap memakai versi awal periodenya.'],
         undo='Tidak bisa dibatalkan. Buat versi baru untuk mengoreksinya.', confirm='Ya, Berlakukan Profil')
describe('clickerp.kpi.target', 'action_approve', 'high', 'Menyetujui target ini dan memberlakukannya.',
         effects=['Target lama untuk sasaran yang sama digantikan, tanpa berlaku mundur.'],
         undo='Tidak bisa dibatalkan. Usulkan target baru untuk mengoreksinya.', confirm='Ya, Berlakukan Target')
describe('clickerp.kpi.target', 'action_reject', 'medium', 'Menolak usulan target ini.',
         undo='Tidak bisa dibuka lagi. Usulkan target baru.')
describe('clickerp.work.adjustment', 'action_approve', 'high', 'Menyetujui koreksi ini dan menerapkannya pada angka kinerja.',
         effects=['Angka mentahnya tetap tersimpan.', 'Pihak terkait diberi tahu keputusannya.'],
         undo='Keputusannya tidak dapat dibatalkan.', confirm='Ya, Setujui Koreksi')
describe('clickerp.work.adjustment', 'action_reject', 'medium', 'Menolak pengajuan koreksi ini.',
         undo='Keputusannya tidak dapat dibatalkan.')
describe('clickerp.kpi.period', 'action_recompute', 'low', 'Menghitung ulang hasil periode yang belum terkunci.')
describe('clickerp.kpi.period.lock', 'action_lock', 'high', 'Menghitung terakhir kali, lalu mengunci hasil periode ini.',
         effects=['Periode tidak dihitung ulang lagi.'],
         undo='Tidak bisa dibuka lagi. Perbaikan lewat “Ajukan Koreksi” pada hasilnya.',
         opens='Jendela ini sudah menampilkan kesiapan dan meminta centang pemeriksaan')
describe('clickerp.work.reassign', 'action_apply', 'medium', 'Mengalihkan, mendelegasikan, atau menambah pendamping sesuai cara yang dipilih.',
         effects=['Alasannya dicatat di riwayat pekerjaan.'],
         undo='Alihkan lagi bila orangnya keliru.')


@facts('clickerp.work.adjustment', 'action_approve')
def _(records):
    return [r.display_name for r in records[:3]]


@facts('clickerp.kpi.target', 'action_approve')
def _(records):
    return [r.display_name for r in records[:3]]
