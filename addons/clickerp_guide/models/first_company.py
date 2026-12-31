"""Database baru langsung menjadi perusahaan Indonesia, sebelum bagan akun, pajak, dan mata uangnya terbentuk."""
from odoo import models


class ResCompany(models.Model):
    _inherit = 'res.company'

    def _start_in_indonesia(self):
        """Hanya untuk database yang benar-benar baru: satu perusahaan bernegara bawaan, dan akuntansinya belum terpasang.

        Modul ini terpasang lebih dulu daripada akuntansi, jadi bagan akun yang terpilih adalah bagan akun Indonesia."""
        company = self.sudo().search([])
        default = self.env.ref('base.us', raise_if_not_found=False)
        if len(company) != 1 or company.country_id - (default or company.country_id) or 'account.move' in self.env:
            return
        rupiah, indonesia = self.env.ref('base.IDR'), self.env.ref('base.id')
        rupiah.active = True
        company.write({'country_id': indonesia.id, 'currency_id': rupiah.id})
        for owner in (company.partner_id, self.env.ref('base.user_admin', raise_if_not_found=False)):
            if owner and not owner.tz:
                owner.tz = 'Asia/Jakarta'
