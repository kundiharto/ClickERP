"""PPh yang dipotong pelanggan saat membayar: dikenali dari selisihnya, dibukukan ke PPh dibayar dimuka, lalu bukti potongnya ditunggu."""
from odoo import models
from odoo.exceptions import UserError


class AccountBankStatementLine(models.Model):
    _inherit = 'account.bank.statement.line'

    def _clickerp_tax_bases(self, amls):
        """{item: {'jasa': DPP, 'barang': DPP}} untuk faktur yang belum pernah dibayar; potongan dihitung dari DPP, bukan dari sisa tagihannya."""
        cc, bases = self.company_id.currency_id, {}
        for aml in amls:
            move = aml.move_id
            if move.move_type != 'out_invoice' or cc.compare_amounts(move.amount_residual, move.amount_total) or len(move.line_ids.filtered(lambda l: l.display_type == 'payment_term')) > 1:
                continue
            lines = move.invoice_line_ids.filtered(lambda l: l.display_type == 'product')
            service = -sum(lines.filtered(lambda l: l.product_id.type == 'service').mapped('balance'))
            total = -sum(lines.mapped('balance'))
            bases[aml.id] = {'service': service, 'goods': total - service, 'total': total}
        return bases

    def _clickerp_tax_base(self, tax_object, base):
        """PPh 23 hanya atas jasa dan PPh 22 hanya atas barang, bila fakturnya memuat keduanya."""
        name = {'pph23': 'service', 'pph21': 'service', 'pph22': 'goods'}.get(tax_object.kind, 'total')
        return base[name] or base['total']

    def _clickerp_deduction_rules(self, items):
        rules = super()._clickerp_deduction_rules(items)
        if not self.env['clickerp.tax.object'].has_access('read'):
            return rules
        bases, cc = self._clickerp_tax_bases(items), self.company_id.currency_id
        for tax_object in self.env['clickerp.tax.config']._get(self.company_id)._customer_tax_objects() if bases else []:
            account = tax_object._prepaid_account(self.company_id)
            if not account:
                continue
            amounts = {key: tax_object._compute_amounts(self._clickerp_tax_base(tax_object, base), True, cc)[2] for key, base in bases.items()}
            label = dict(tax_object._fields['kind']._description_selection(self.env))[tax_object.kind].split(' (')[0]
            rules.append({'label': f'{label} {tax_object.rate:g}%', 'account_id': account.id, 'account': f'{account.code} {account.name}',
                          'tax_object_id': tax_object.id, 'amounts': amounts})
        return rules

    def clickerp_reconcile(self, matches=None, writeoff=None, model_id=None):
        """Selisih yang diberi objek pajak dihitung ulang di sini, lalu dicatat sebagai bukti potong yang ditunggu."""
        if not (writeoff or {}).get('tax_object_id'):
            return super().clickerp_reconcile(matches, writeoff, model_id)
        self.ensure_one()
        tax_object = self.env['clickerp.tax.object'].browse(int(writeoff['tax_object_id'])).exists()
        account = tax_object._prepaid_account(self.company_id)
        cc, amls = self.company_id.currency_id, self.env['account.move.line'].browse([int(m['aml_id']) for m in matches or []])
        rule = next((r for r in self._clickerp_deduction_rules(amls) if r['tax_object_id'] == tax_object.id), None)
        plan, _need, _need_cc = self._clickerp_plan(matches, writeoff, model_id)
        gap = sum(vals['debit'] - vals['credit'] for vals, _aml, extra in plan if extra.get('writeoff'))
        expected = sum(rule['amounts'].get(aml.id, 0.0) for aml in amls) if rule else 0.0
        if not account or not rule or set(amls.ids) - set(rule['amounts']) or gap <= 0 or abs(gap - expected) > len(amls):
            raise UserError('Selisihnya tidak lagi sama dengan PPh faktur-faktur ini. Tutup panelnya, buka lagi, lalu pilih ulang.')
        partner, invoices = amls.partner_id.commercial_partner_id[:1], amls.move_id
        bases = self._clickerp_tax_bases(amls)
        info = super().clickerp_reconcile(matches, {'account_id': account.id, 'label': writeoff.get('label')}, None)
        self.env['clickerp.tax.withheld'].create({
            'company_id': self.company_id.id, 'partner_id': partner.id, 'date': self.date, 'tax_object_id': tax_object.id, 'amount': cc.round(gap),
            'base': cc.round(sum(self._clickerp_tax_base(tax_object, base) for base in bases.values())),
            'invoice_ids': [(6, 0, invoices.ids)], 'move_id': self.move_id.id})
        return info

    def action_undo_reconciliation(self):
        result = super().action_undo_reconciliation()
        self._clickerp_cancel_withheld()
        return result

    def unlink(self):
        self._clickerp_cancel_withheld()
        return super().unlink()

    def _clickerp_cancel_withheld(self):
        self.env['clickerp.tax.withheld'].search([('move_id', 'in', self.move_id.ids), ('cancelled', '=', False)])._cancel(
            self.env._('Pencocokan banknya dibatalkan, jadi potongan ini tidak lagi dibukukan.'))
