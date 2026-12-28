from odoo import fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

FINANCE = 'account.group_account_user'


class AccountBankStatementLine(models.Model):
    _inherit = 'account.bank.statement.line'

    fund_case_ids = fields.One2many('clickerp.fund.case', 'statement_line_id', 'Kasus Dana Masuk')

    def _money_text(self):
        self.ensure_one()
        return f'{self.date:%d/%m/%Y} · {formatLang(self.env, self._clickerp_amount(), currency_obj=self._clickerp_currency())} · {self.payment_ref or "-"}'

    def action_money_case(self):
        """Dari layar Rekonsiliasi: buka kasusnya, atau buat bila belum ada."""
        self.ensure_one()
        if not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._('Penyelidikan dana masuk dikerjakan Keuangan.'))
        self.check_access('read')
        if self.amount <= 0:
            raise UserError(self.env._('Hanya uang masuk yang diselidiki di sini.'))
        case = self.fund_case_ids or self.env['clickerp.fund.case']._open_for(self)
        return {'type': 'ir.actions.act_window', 'name': case.name, 'res_model': case._name, 'res_id': case.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def clickerp_reconcile(self, matches=None, writeoff=None, model_id=None):
        """Uang masuk tanpa faktur yang dijadikan pendapatan wajib beralasan. Aturan rekonsiliasi (misalnya bunga bank) tidak ditanya: alasannya aturannya."""
        account = self.env['account.account'].browse(int((writeoff or {}).get('account_id') or 0)).exists()
        income = self.amount > 0 and not matches and account.internal_group == 'income'
        reason = ((writeoff or {}).get('label') or '').strip()
        if income and not reason:
            raise UserError(self.env._('Uang masuk ini akan menjadi pendapatan tanpa faktur. Tulis asalnya di “Label”. Bila pemiliknya belum diketahui, biarkan terbuka atau klik “Selidiki”.'))
        result = super().clickerp_reconcile(matches, writeoff, model_id)
        self._money_out(matches, account)
        if income:
            self.env['clickerp.money.event']._record(self, 'income_without_invoice', self._money_text(), reason=reason, account=account.code)
        return result

    def _money_refunds(self):
        """Pengajuan pengembalian yang pembayarannya cocok dengan mutasi ini."""
        lines = self.sudo().move_id.line_ids
        return (lines.matched_debit_ids.debit_move_id | lines.matched_credit_ids.credit_move_id).move_id.origin_payment_id.refund_disbursement_ids.request_id

    def _money_out(self, matches, account):
        """Uang keluar yang langsung dipasangkan ke kredit atau titipan pelanggan, tanpa pengajuan. Uangnya sudah keluar, jadi tidak ditolak; hanya dicatat."""
        self._money_refunds()._sync_bank()
        company = self.company_id.sudo()
        if self.amount >= 0 or company.money_refund_policy == 'off':
            return
        used = self.env['account.move.line'].sudo().browse([int(match['aml_id']) for match in matches or []]).filtered(lambda line: line.balance < 0 and not line.move_id.origin_payment_id)
        accounts = used.account_id | account.sudo()
        if accounts.filtered(lambda acc: acc.account_type == 'asset_receivable' or acc == company.money_deposit_account_id):
            self.env['clickerp.money.event']._record(self, 'outside_request', self._money_text(), amount=self.amount, date=str(self.date))

    def action_undo_reconciliation(self):
        refunds = self._money_refunds()
        result = super().action_undo_reconciliation()
        refunds._sync_bank()
        return result

    def unlink(self):
        """Uang masuk yang sedang diselidiki tidak hilang diam-diam, dan setiap penghapusannya tercatat."""
        incoming = self.filtered(lambda line: line.amount > 0)
        if not self.env.su:
            busy = incoming.sudo().fund_case_ids.filtered(lambda case: case.partner_id or case.work_state != 'new' or case.asked_user_id)
            if busy:
                raise UserError(self.env._('Uang masuk ini sedang diselidiki: %s. Selesaikan kasusnya dulu; mutasinya tidak bisa dihapus.', ', '.join(busy.mapped('name'))))
        for line in incoming:
            self.env['clickerp.money.event']._record(line, 'line_deleted', line._money_text(), amount=line.amount, date=str(line.date), label=line.payment_ref,
                                                     journal=line.journal_id.code, import_id=line.clickerp_import_id or '')
        refunds = self._money_refunds()
        result = super().unlink()
        refunds._sync_bank()
        return result
