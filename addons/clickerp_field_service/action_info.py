"""Penjelasan tombol Layanan Lapangan."""
from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

describe('project.task', 'action_fsm_validate', 'high', 'Menyelesaikan tugas lapangan: timer dihentikan, material dicatat, dan laporannya dikunci.',
         effects=['Bila proyeknya mencatat stok, material disiapkan sebagai pengiriman; stok berkurang setelah divalidasi.',
                  'Material dan tanda tangan pelanggan tidak bisa diubah lagi.', 'Bila berasal dari tiket, laporannya dilampirkan di tiket dan agennya diingatkan.'],
         undo='Status tugas bisa dibuka lagi, tetapi pengiriman material dan catatan biaya yang sudah dibuat tetap ada.',
         check='Material, lembar kerja, dan tanda tangannya sudah lengkap.', confirm='Ya, Selesaikan Tugas')
describe('project.task', 'action_fsm_create_invoice', 'high', 'Membuat pesanan penjualan dari material dan jam kerja tugas ini. Belum membuat faktur.',
         effects=['Bila proyeknya diatur demikian, pesanannya langsung dikonfirmasi.'],
         undo='Pesanannya bisa dibatalkan dari formulir pesanan.', check='Material, harga, dan jam kerjanya sudah benar.', confirm='Ya, Buat Pesanan')
describe('project.task', 'action_fsm_timer_start', 'medium', 'Mulai menghitung waktu kerja Anda di tugas ini.', undo='Klik “Hentikan Timer” untuk menyudahinya.')
describe('project.task', 'action_fsm_timer_stop', 'medium', 'Menghentikan timer Anda dan menyimpan waktunya.',
         effects=['Bila proyeknya punya akun biaya, jam kerjanya dicatat sebagai biaya proyek.'],
         undo='Klik “Mulai Timer” untuk melanjutkan; waktu yang sudah tersimpan tidak terhapus.')
describe('project.task', 'action_schedule_planning', 'medium', 'Membuat jadwal di Planning untuk setiap pelaksana sesuai jadwal tugas ini.',
         effects=['Pelaksana yang sudah punya jadwal untuk tugas ini tidak dibuatkan lagi.'], undo='Hapus jadwalnya di Planning bila keliru.')
describe('project.task', 'action_fill_worksheet', 'medium', 'Menyiapkan lembar kerja dari templat proyeknya.', undo='Isiannya bisa diubah selama tugas belum selesai.')
describe('clickerp.fsm.plan.task', 'action_create_task', 'medium', 'Membuat tugas lapangan dari tiket ini dengan teknisi dan jadwalnya.',
         effects=['Teknisi yang dipilih mendapat tugas kunjungan.', 'Lampiran tiket ikut disalin.'], undo='Tugasnya bisa diubah atau dibatalkan di Layanan Lapangan.')


@asks_when('project.task', 'action_fsm_create_invoice')
def _ask_order(tasks):
    return tasks.project_id.fsm_confirm_order


@facts('project.task', 'action_fsm_validate')
def _validate(tasks):
    goods = sum(len(t.fsm_material_ids) for t in tasks if t.project_id.fsm_track_stock and not t.fsm_picking_id)
    return [tasks.env._('%s baris material akan dicatat keluar.', goods)] if goods else []
