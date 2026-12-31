"""Penjelasan tombol Janji Temu."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('clickerp.appointment.booking', 'action_decline', 'high', 'Menolak permintaan janji temu dan mengabari pemesannya lewat email.',
         effects=['Email penolakan masuk antrean kirim ke pemesan.'], undo='Tidak bisa dibatalkan. Bila jadi diterima, buat pemesanan baru.',
         confirm='Ya, Tolak Janji Temu')
describe('clickerp.appointment.booking', 'action_cancel', 'high', 'Membatalkan janji temu dan mengabari pemesannya lewat email.',
         effects=['Jadwalnya di kalender dihapus.', 'Email pembatalan masuk antrean kirim ke pemesan.'],
         undo='Tidak bisa dibatalkan. Bila tetap bertemu, buat pemesanan baru.', confirm='Ya, Batalkan Janji Temu')
describe('clickerp.appointment.type', 'action_toggle_published', 'medium', 'Membuka atau menutup halaman pemesanan jenis janji temu ini untuk publik.',
         undo='Klik tombol yang sama lagi (“Publikasikan” atau “Batalkan Publikasi”).')


@facts('clickerp.appointment.booking', 'action_decline', 'action_cancel')
def _recipients(bookings):
    active = bookings.filtered(lambda b: b.state not in ('cancelled', 'declined'))
    if len(active) > 1:
        return [bookings.env._('%s pemesan akan dikirimi email.', len(active))]
    return [bookings.env._('Email dikirim ke %s.', active.email)] if active else []
