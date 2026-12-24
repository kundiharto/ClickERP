from odoo import models
from odoo.tools import format_date
from odoo.tools.misc import formatLang

from .duplicate_mixin import Match

FAMILY = {'in_invoice': ('in_invoice', 'in_receipt'), 'in_receipt': ('in_invoice', 'in_receipt'), 'in_refund': ('in_refund',)}


class AccountMove(models.Model):
    _name = 'account.move'
    _inherit = ['clickerp.duplicate.mixin', 'account.move']

    _duplicate_depends = ('ref', 'partner_id', 'invoice_date', 'move_type', 'company_id', 'state', 'payment_state', 'duplicated_ref_ids')
    _duplicate_hold_fields = ('ref', 'partner_id', 'invoice_date')
    _duplicate_owner = 'invoice_user_id'

    def _duplicate_live(self):
        """Tagihan yang dibatalkan atau dibalik penuh boleh dimasukkan lagi dengan nomor yang sama."""
        return self.move_type in FAMILY and self.state != 'cancel' and self.payment_state != 'reversed'

    def _duplicate_matches(self):
        """Pasti sama: pemasok, nomor, dan tanggalnya sama. Tanggal berbeda cukup diperingatkan, karena tagihan bulanan sering memakai
        nomor pelanggan yang sama. Nomor yang sama di tahun lain diabaikan, seperti aturan inti."""
        if not self._duplicate_live():
            return []
        matches = []
        if self.ref and self.commercial_partner_id:
            same = self._duplicate_same_number('ref', self.ref, [
                ('id', '!=', self._origin.id), ('company_id', '=', self.company_id.id), ('move_type', 'in', FAMILY[self.move_type]),
                ('commercial_partner_id', '=', self.commercial_partner_id.id), ('state', '!=', 'cancel'), ('payment_state', '!=', 'reversed')])
            for bill in same:
                dates = (self.invoice_date, bill.invoice_date)
                if all(dates) and dates[0].year != dates[1].year:
                    continue
                exact = self._duplicate_same_text(self.ref, bill.ref)
                certain = exact and all(dates) and dates[0] == dates[1]
                matches.append(Match(bill, self.env._('nomor dan tanggal sama') if certain else self.env._('nomor sama')
                                     if exact else self.env._('nomor mirip'), certain))
        if self.state == 'draft':
            matches += [Match(bill, self.env._('tanggal dan nilai sama'), False) for bill in self.duplicated_ref_ids._origin
                        if bill.sudo()._duplicate_live()]
        return matches if self.state == 'draft' else [m for m in matches if m.certain]

    def _duplicate_detail(self):
        state = dict(self._fields['state']._description_selection(self.env))[self.state]
        return ' · '.join(filter(None, (format_date(self.env, self.invoice_date), formatLang(self.env, self.amount_total, currency_obj=self.currency_id), state)))

    def _duplicate_keys(self):
        if not (self._duplicate_live() and self.ref and self.invoice_date):
            return []
        return [f'{self.company_id.id}|{self.commercial_partner_id.id}|{FAMILY[self.move_type][0]}|{self.ref.strip().lower()}|{self.invoice_date}']

    def _duplicate_hold_hint(self):
        return self.env._('Tidak bisa disimpan atau dikonfirmasi. Buka tagihan yang sudah ada, atau perbaiki nomor dan tanggalnya bila salah ketik.')

    def action_post(self):
        if not self.env.su:
            self._duplicate_hold()
        return super().action_post()
