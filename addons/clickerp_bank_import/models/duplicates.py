from collections import defaultdict

from odoo import fields, models
from odoo.exceptions import UserError


class ClickerpBankDuplicate(models.TransientModel):
    _name = 'clickerp.bank.duplicate'
    _description = 'Temukan transaksi duplikat'

    journal_id = fields.Many2one('account.journal', 'Jurnal', required=True, domain="[('type', 'in', ('bank', 'cash', 'credit'))]")
    date_from = fields.Date('Tanggal Mulai', required=True, default=lambda s: fields.Date.today().replace(day=1))
    line_ids = fields.One2many('clickerp.bank.duplicate.line', 'wizard_id', 'Transaksi duplikat')

    def action_find(self):
        self.ensure_one()
        self.line_ids.unlink()
        lines = self.env['account.bank.statement.line'].search(
            [('journal_id', '=', self.journal_id.id), ('date', '>=', self.date_from)], order='date, id')
        groups = defaultdict(list)
        for ln in lines:  # dasar deteksi dokumen: jumlah, tanggal, nomor rekening
            groups[(ln.date, round(ln.amount, 6), ln.sanitized_account_number or '')].append(ln)
        vals, n = [], 0
        for _key, items in groups.items():
            if len(items) > 1:
                n += 1
                for i, ln in enumerate(items):
                    vals.append({'wizard_id': self.id, 'statement_line_id': ln.id, 'group_no': n, 'selected': i > 0 and not ln.is_reconciled})
        self.env['clickerp.bank.duplicate.line'].create(vals)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Transaksi Ganda'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def action_delete_selected(self):
        self.ensure_one()
        chosen = self.line_ids.filtered('selected')
        if not chosen:
            raise UserError('Pilih transaksi yang akan dihapus.')
        locked = chosen.filtered(lambda l: l.statement_line_id.is_reconciled)
        if locked:
            raise UserError('Transaksi yang sudah direkonsiliasi tidak dapat dihapus. Batalkan rekonsiliasinya dulu.')
        chosen.mapped('statement_line_id').unlink()
        return self.action_find()


class ClickerpBankDuplicateLine(models.TransientModel):
    _name = 'clickerp.bank.duplicate.line'
    _description = 'Baris transaksi duplikat'
    _order = 'group_no, id'

    wizard_id = fields.Many2one('clickerp.bank.duplicate', ondelete='cascade')
    statement_line_id = fields.Many2one('account.bank.statement.line', 'Transaksi', ondelete='cascade')
    group_no = fields.Integer('Grup')
    selected = fields.Boolean('Pilih')
    date = fields.Date('Tanggal', related='statement_line_id.date')
    payment_ref = fields.Char('Keterangan', related='statement_line_id.payment_ref')
    amount = fields.Monetary('Jumlah', related='statement_line_id.amount', currency_field='currency_id')
    currency_id = fields.Many2one(related='statement_line_id.currency_id')
    is_reconciled = fields.Boolean('Sudah Direkonsiliasi', related='statement_line_id.is_reconciled')
