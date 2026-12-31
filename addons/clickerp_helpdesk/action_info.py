"""Penjelasan tombol Helpdesk."""
from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

describe('clickerp.helpdesk.ticket', 'action_close', 'high', 'Menutup tiket dengan memindahkannya ke tahap penutup timnya.',
         effects=['Waktu tutup dicatat dan target SLA-nya dinilai.', 'Bila tahap penutupnya diatur, pelanggan dikirimi email atau permintaan penilaian.'],
         undo='Pindahkan lagi tahapnya untuk membuka tiket; email yang sudah dikirim tidak bisa ditarik.', confirm='Ya, Tutup Tiket')
describe('clickerp.helpdesk.merge.wizard', 'action_merge', 'critical', 'Menggabungkan tiket yang dipilih ke satu tiket tujuan.',
         effects=['Pesan, lampiran, pengikut, label, dan uraian tiket lain dipindahkan ke tiket tujuan.', 'Tiket lainnya diarsipkan.'],
         undo='Tidak bisa dipisahkan lagi.', check='Tiket tujuannya sudah benar dan semuanya memang keluhan yang sama.', confirm='Ya, Gabungkan Tiket')
describe('clickerp.helpdesk.ticket', 'action_ai_classify', 'medium', 'Mengisi label, tipe, dan prioritas tiket dari isi tiketnya.',
         effects=['Tipe dan prioritas yang sudah Anda isi tidak ditimpa.', 'Bila AI sudah diatur, isi tiket dikirim ke layanan AI; bila belum, dipakai kata yang tertulis di tiket.'],
         undo='Ubah lagi label, tipe, atau prioritasnya di formulir.')
describe('clickerp.helpdesk.ticket', 'action_ai_draft_reply', 'medium', 'Meminta AI menulis draf balasan sebagai catatan internal. Belum dikirim ke pelanggan.',
         effects=['Isi tiket dikirim ke layanan AI.'], undo='Drafnya boleh diabaikan; pelanggan tidak melihatnya.')
describe('clickerp.helpdesk.ticket', 'action_convert_to_lead', 'medium', 'Membuat peluang penjualan dari tiket ini, lalu mengarsipkan tiketnya.',
         undo='Tiketnya bisa dikembalikan lewat menu Aksi (batal arsip); peluangnya tetap ada.')


@asks_when('clickerp.helpdesk.ticket', 'action_close')
def _ask_close(tickets):
    """Hanya ditanyakan bila menutupnya mengirim sesuatu ke pelanggan."""
    stage = tickets.team_id._close_stage()
    return bool(tickets.partner_email and (stage.template_id or (stage.rating_request and tickets.team_id.use_rating)))


@facts('clickerp.helpdesk.ticket', 'action_close')
def _close(tickets):
    mail = tickets.filtered(lambda t: t.partner_email and (stage := t.team_id._close_stage()) and (stage.template_id or (stage.rating_request and t.team_id.use_rating)))
    if not mail:
        return []
    if len(mail) > 1:
        return [tickets.env._('%s pelanggan akan dikirimi email.', len(mail))]
    return [tickets.env._('Email dikirim ke %s.', mail.partner_email)]


@facts('clickerp.helpdesk.merge.wizard', 'action_merge')
def _merge(wizards):
    return [wizards.env._('%(n)s tiket digabung ke %(t)s.', n=len(w.ticket_ids - w.target_id), t=w.target_id.display_name) for w in wizards if w.target_id]
