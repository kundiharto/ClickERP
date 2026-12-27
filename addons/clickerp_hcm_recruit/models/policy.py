from odoo import fields, models


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    recruit_min_cards = fields.Integer('Lembar Wawancara Sebelum Penawaran', default=1, tracking=True, help='Pelamar tidak bisa masuk tahap penawaran sebelum sebanyak ini lembar dikirim. 0 berarti tidak diperiksa.')
    hire_contract = fields.Boolean('Kontrak Mulai Sesuai Lamaran', default=True, tracking=True,
                                   help='Tanggal mulai kontrak karyawan baru diisi dari Mulai Bekerja yang disetujui pelamar. Bila mati, tanggalnya diisi sendiri dan ia belum ikut digaji sampai terisi.')
    ai_assist = fields.Boolean('Bantuan AI untuk SDM', default=False, tracking=True,
                               help='Hanya menyusun draf untuk dibaca orang. Perlu dinyalakan juga oleh Administrator server, dan memakai penyedia AI perusahaan Anda sendiri.')

    _recruit_numbers = models.Constraint('CHECK(recruit_min_cards BETWEEN 0 AND 10)', 'Jumlah lembar wawancara antara 0 dan 10.')

    def _summary_lines(self):
        _ = self.env._
        return super()._summary_lines() + [(_('Sebelum penawaran kerja'), _('%s lembar wawancara', self.recruit_min_cards) if self.recruit_min_cards else _('tanpa syarat wawancara')),
                                           (_('Tanggal kontrak karyawan baru'), _('mengikuti lamarannya') if self.hire_contract else _('diisi sendiri')),
                                           (_('Bantuan AI'), _('menyala, hanya draf') if self.ai_assist else _('mati'))]
