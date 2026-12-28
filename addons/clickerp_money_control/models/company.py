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
