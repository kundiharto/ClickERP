from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    money_case_days = fields.Integer('Kasus Dibuka Setelah (hari)', default=1)
    money_deadline_days = fields.Integer('Tenggat Kasus (hari)', default=3)
    money_duplicate_days = fields.Integer('Rentang Bayar Ganda (hari)', default=14)
    money_user_id = fields.Many2one('res.users', 'Penanggung Jawab Dana Masuk')
    money_unidentified_account_id = fields.Many2one('account.account', 'Akun Dana Belum Teridentifikasi')
    money_deposit_account_id = fields.Many2one('account.account', 'Akun Titipan yang Harus Dikembalikan')
    money_anchor_email = fields.Char('Email Penyimpan Hash')

    money_portal_state = fields.Selection([('closed', 'Tertutup'), ('trial', 'Uji coba'), ('open', 'Dibuka')], 'Portal Pengembalian', default='closed', required=True)
    money_refund_limit = fields.Monetary('Batas Tanpa Bukti Rekening', default=5_000_000)
    money_contact_hours = fields.Integer('Masa Tunggu Alamat Baru (jam)', default=72)
    money_otp_minutes = fields.Integer('Masa Berlaku Kode (menit)', default=10)
    money_otp_tries = fields.Integer('Batas Salah Kode', default=5)
    money_otp_hour = fields.Integer('Kiriman Kode per Jam', default=5)
    money_otp_day = fields.Integer('Kiriman Kode per Hari', default=10)
    money_evidence_days = fields.Integer('Masa Simpan Berkas (hari)', default=90)

    money_checker_may_approve = fields.Boolean('Pemeriksa Rekening Boleh Menyetujui')
    money_approval_days = fields.Integer('Ingatkan Penyetuju Setelah (hari)', default=2)

    money_refund_policy = fields.Selection([('off', 'Dibiarkan'), ('warn', 'Dicatat'), ('required', 'Ditolak')], 'Pengembalian di Luar Pengajuan', default='warn', required=True)
    money_origin_only = fields.Boolean('Salah Transfer Hanya ke Rekening Asal', default=True)
    money_match_days = fields.Integer('Ingatkan Mutasi Keluar Setelah (hari)', default=5)

    money_refund_days = fields.Integer('Tenggat Pengembalian (hari)', default=14)

    # Longgar boleh, tetapi tidak sampai kodenya bisa ditebak atau alamat baru langsung dipercaya.
    _money_otp = models.Constraint('CHECK (money_otp_minutes BETWEEN 3 AND 30 AND money_otp_tries BETWEEN 3 AND 10 AND money_otp_hour BETWEEN 1 AND 20 AND money_otp_day BETWEEN 1 AND 50)',
                                   'Kode berlaku 3–30 menit, batas salah 3–10 kali, kiriman 1–20 per jam dan 1–50 per hari.')
    _money_keep = models.Constraint('CHECK (money_contact_hours BETWEEN 24 AND 720 AND money_evidence_days BETWEEN 1 AND 3650 AND money_refund_limit >= 0 AND money_approval_days BETWEEN 0 AND 60 AND money_match_days BETWEEN 0 AND 60 AND money_refund_days BETWEEN 0 AND 365)',
                                    'Masa tunggu alamat baru 24–720 jam, masa simpan berkas 1–3650 hari, batas nominal tidak negatif, pengingat 0–60 hari, dan tenggat pengembalian 0–365 hari.')

    @api.constrains('money_case_days', 'money_deadline_days', 'money_duplicate_days')
    def _check_money_days(self):
        if any(not 0 <= days <= 365 for company in self for days in (company.money_case_days, company.money_deadline_days, company.money_duplicate_days)):
            raise ValidationError(self.env._('Isi jumlah hari antara 0 dan 365.'))

    @api.constrains('money_unidentified_account_id', 'money_deposit_account_id')
    def _check_money_accounts(self):
        for company in self:
            deposit, pool = company.money_deposit_account_id, company.money_unidentified_account_id
            if deposit and deposit.account_type != 'liability_payable':
                raise ValidationError(self.env._('Akun titipan harus berjenis Utang, supaya uangnya nanti bisa dibayarkan kembali lewat pembayaran biasa.'))
            if pool and (pool.account_type != 'liability_current' or not pool.reconcile):
                raise ValidationError(self.env._('Akun dana belum teridentifikasi harus berjenis Liabilitas Lancar dan bisa direkonsiliasi.'))
