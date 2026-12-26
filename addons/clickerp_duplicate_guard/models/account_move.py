from odoo import models
from odoo.tools import SQL, format_date
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_l10n_id_tax.models.res_partner import digits
from odoo.addons.clickerp_smartfill.lib.identifiers import compact

from .duplicate_mixin import Match

FAMILY = {'in_invoice': ('in_invoice', 'in_receipt'), 'in_receipt': ('in_invoice', 'in_receipt'), 'in_refund': ('in_refund',)}
SERIAL = 13     # digit terakhir nomor Faktur Pajak; di depannya kode transaksi dan kode status (normal atau pengganti)


class AccountMove(models.Model):
    _name = 'account.move'
    _inherit = ['clickerp.duplicate.mixin', 'account.move']

    _duplicate_depends = ('ref', 'partner_id', 'invoice_date', 'move_type', 'company_id', 'state', 'payment_state', 'duplicated_ref_ids',
                          'clickerp_fp_number')
    _duplicate_hold_fields = ('ref', 'partner_id', 'invoice_date', 'clickerp_fp_number')
    _duplicate_owner = 'invoice_user_id'

    def _duplicate_live(self):
        """Tagihan yang dibatalkan atau dibalik penuh boleh dimasukkan lagi dengan nomor yang sama."""
        return self.move_type in FAMILY and self.state != 'cancel' and self.payment_state != 'reversed'

    def _duplicate_from_expense(self):
        """Tagihan dari klaim biaya karyawan. Kolom nomornya berisi uraian belanja ("Hotel satu malam"), bukan nomor dokumen."""
        return self.move_type == 'in_receipt' and 'expense_ids' in self._fields and bool(self.sudo().expense_ids)

    def _duplicate_same_expense(self, bill):
        return bool(self.invoice_date) and self.invoice_date == bill.invoice_date and self.currency_id.compare_amounts(self.amount_total, bill.amount_total) == 0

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
                if self._duplicate_from_expense() or bill._duplicate_from_expense():
                    if self._duplicate_same_expense(bill):
                        matches.append(Match(bill, self.env._('uraian, tanggal, dan nilai sama'), False))
                    continue
                dates = (self.invoice_date, bill.invoice_date)
                if all(dates) and dates[0].year != dates[1].year:
                    continue
                exact = self._duplicate_same_text(self.ref, bill.ref)
                certain = exact and all(dates) and dates[0] == dates[1]
                matches.append(Match(bill, self.env._('nomor dan tanggal sama') if certain else self.env._('nomor sama')
                                     if exact else self.env._('nomor mirip'), certain))
        if self.state == 'draft':
            matches += [Match(bill, self.env._('tanggal dan nilai sama'), False) for bill in self.duplicated_ref_ids._origin
                        if bill.sudo()._duplicate_live()
                        and (not (self._duplicate_from_expense() or bill._duplicate_from_expense()) or self._duplicate_same_expense(bill))]
        else:
            matches = [match for match in matches if match.certain]
        return matches + self._duplicate_tax_invoice_matches()      # nomornya sering baru diisi setelah tagihan diposting

    def _duplicate_tax_invoice_matches(self):
        """Satu Faktur Pajak diterbitkan satu penjual, jadi nomor yang sama dari pemasok lain pasti salah. Dari pemasok yang sama belum tentu:
        faktur pajak gabungan mencakup beberapa tagihan. Faktur pengganti memakai seri yang sama dengan kode status lain."""
        number = digits(self.clickerp_fp_number)
        if len(number) < SERIAL:
            return []
        Move = self.sudo()
        query = Move._search([
            ('id', '!=', self._origin.id), ('company_id', '=', self.company_id.id), ('move_type', 'in', FAMILY[self.move_type]),
            ('state', '!=', 'cancel'), ('payment_state', '!=', 'reversed'), ('clickerp_fp_number', '!=', False)])
        query.add_where(SQL("right(regexp_replace(%s, '[^0-9]', '', 'g'), %s) = %s", query.table['clickerp_fp_number'], SERIAL, number[-SERIAL:]))
        matches = []
        for bill in Move.browse(query):
            if digits(bill.clickerp_fp_number) != number:
                matches.append(Match(bill, self.env._('seri Faktur Pajak sama, kodenya berbeda (faktur pengganti?)'), False))
            elif self.commercial_partner_id and bill.commercial_partner_id != self.commercial_partner_id:
                matches.append(Match(bill, self.env._('No. Seri Faktur Pajak sama, padahal pemasoknya %s', bill.commercial_partner_id.name), True))
            elif self.ref and compact(self.ref) == compact(bill.ref):
                matches.append(Match(bill, self.env._('No. Seri Faktur Pajak dan nomor tagihan sama'), True))
            else:
                matches.append(Match(bill, self.env._('No. Seri Faktur Pajak sama; wajar bila faktur pajak gabungan'), False))
        return matches

    def _duplicate_detail(self):
        state = dict(self._fields['state']._description_selection(self.env))[self.state]
        return ' · '.join(filter(None, (format_date(self.env, self.invoice_date), formatLang(self.env, self.amount_total, currency_obj=self.currency_id), state)))

    def _duplicate_keys(self):
        if not self._duplicate_live():
            return []
        keys, scope = [], f'{self.company_id.id}|{FAMILY[self.move_type][0]}'
        if self.ref and self.invoice_date and not self._duplicate_from_expense():
            keys.append(f'{scope}|{self.commercial_partner_id.id}|{self.ref.strip().lower()}|{self.invoice_date}')
        if self.clickerp_fp_number:
            keys.append(f'{scope}|faktur pajak|{digits(self.clickerp_fp_number)}')
        return keys

    def _duplicate_hold_hint(self):
        return self.env._('Tidak bisa disimpan atau dikonfirmasi. Buka tagihan yang sudah ada, atau perbaiki nomornya bila salah ketik.')

    def _needs_bill_number(self):
        """Tagihan dari order pembelian selalu punya dokumen pemasok, jadi nomornya ditanyakan. Listrik, sewa, dan klaim biaya tidak."""
        return (len(self) == 1 and self.state == 'draft' and self.move_type in ('in_invoice', 'in_receipt') and not (self.ref or '').strip()
                and bool(self.invoice_line_ids.purchase_line_id) and not self._duplicate_from_expense())

    def action_post(self):
        if self.env.context.get('clickerp_ask_bill_number'):    # hanya dari tombol di formulir; proses otomatis tidak ditanya
            self = self.with_context(clickerp_ask_bill_number=False)
            if self._needs_bill_number():
                wizard = self.env['clickerp.bill.number'].create({'move_id': self.id})
                keep = ('validate_analytic', 'disable_abnormal_invoice_detection')
                return {'type': 'ir.actions.act_window', 'name': self.env._('Nomor Tagihan Pemasok'), 'res_model': wizard._name, 'res_id': wizard.id,
                        'view_mode': 'form', 'target': 'new', 'context': {k: self.env.context[k] for k in keep if k in self.env.context}}
        if not self.env.su:
            self._duplicate_hold()
        return super().action_post()
