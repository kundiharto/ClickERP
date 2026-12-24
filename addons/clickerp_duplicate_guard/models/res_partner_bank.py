from odoo import models

from .duplicate_mixin import Match


class ResPartnerBank(models.Model):
    _name = 'res.partner.bank'
    _inherit = ['clickerp.duplicate.mixin', 'res.partner.bank']

    _duplicate_depends = ('sanitized_account_number', 'partner_id', 'company_id', 'active')
    _duplicate_owner = None

    def _duplicate_matches(self):
        """Pemilik dan nomor yang sama ditolak sistem inti saat disimpan. Nomor milik orang lain cukup diperingatkan: bisa rekening bersama, salah ketik,
        atau penipuan."""
        if not self.sanitized_account_number or not self.active:
            return []
        same = self.env['res.partner.bank'].sudo().with_context(active_test=False).search([
            ('id', '!=', self._origin.id), ('sanitized_account_number', '=', self.sanitized_account_number),
            ('company_id', 'in', (self.company_id.id, False))])
        partner = self.partner_id._origin
        return [Match(bank, self.env._('pemilik sama') if bank.active else self.env._('pemilik sama, sudah diarsipkan: aktifkan lagi'), True)
                for bank in same if partner and bank.partner_id == partner] + [
                Match(bank, self.env._('milik %s', bank.partner_id.display_name), False)
                for bank in same if bank.active and bank.partner_id.commercial_partner_id != partner.commercial_partner_id]

    def _duplicate_detail(self):
        return self.bank_name or ''
