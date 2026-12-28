"""Hak akhir karyawan di modul lain: tagihannya tidak dicocokkan dengan pembelian, dan tidak terbaca Auditor."""
from odoo import api, models
from odoo.fields import Domain


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _match_result(self):
        """Pesangon tidak pernah punya order pembelian, jadi pembayarannya tidak ditahan karenanya."""
        return (False, []) if self.sudo().hcm_severance_id else super()._match_result()

    @api.model
    def _staff_entry_domain(self):
        return super()._staff_entry_domain() | Domain('hcm_severance_id', '!=', False)
