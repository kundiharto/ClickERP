"""Riwayat impor: berkas mana yang membawa mutasi mana, siapa yang mengimpor, dan sidik berkasnya."""
from odoo import fields, models


class BankImportBatch(models.Model):
    _name = 'clickerp.bank.import.batch'
    _description = 'Riwayat Impor Mutasi'
    _order = 'id desc'
    _rec_name = 'filename'

    journal_id = fields.Many2one('account.journal', 'Rekening', required=True, readonly=True, index=True, ondelete='restrict')
    company_id = fields.Many2one(related='journal_id.company_id', store=True, index=True)
    filename = fields.Char('Nama Berkas', readonly=True)
    file_format = fields.Char('Format', readonly=True)
    file_hash = fields.Char('Sidik Berkas (SHA-256)', readonly=True, help='Untuk memastikan berkas yang disimpan di luar sistem sama dengan yang diimpor.')
    new_count = fields.Integer('Ditambahkan', readonly=True)
    duplicate_count = fields.Integer('Dilewati', readonly=True, help='Baris yang sudah pernah diimpor.')
    line_ids = fields.One2many('account.bank.statement.line', 'clickerp_import_batch_id', 'Mutasi', readonly=True)

    def action_open_lines(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.filename or self.env._('Mutasi'), 'res_model': 'account.bank.statement.line', 'view_mode': 'list,form',
                'views': [(self.env.ref('clickerp_bank_import.view_import_result_list').id, 'list'), (False, 'form')],
                'domain': [('clickerp_import_batch_id', '=', self.id)]}
