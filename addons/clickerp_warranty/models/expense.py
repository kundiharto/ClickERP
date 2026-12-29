from odoo import api, fields, models
from odoo.exceptions import ValidationError

COST = 'clickerp_pi_core.group_pi_cost'


class WarrantyExpense(models.Model):
    """Ongkos klaim yang tidak lewat stok, misalnya ongkos kirim atau jasa bengkel luar. Hanya catatan untuk laporan: tidak membuat jurnal.

    Riwayat perubahannya disimpan di sini, bukan di tiketnya, karena tiket juga dibaca yang tidak berhak melihat biaya."""
    _name = 'clickerp.warranty.expense'
    _description = 'Ongkos Klaim Garansi'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'
    _rec_name = 'note'

    active = fields.Boolean('Dihitung', default=True, tracking=True, help='Matikan bila salah catat. Catatannya tetap tersimpan, tetapi tidak dihitung lagi.')
    ticket_id = fields.Many2one('clickerp.helpdesk.ticket', 'Tiket', readonly=True, ondelete='cascade', index='btree_not_null')
    repair_id = fields.Many2one('repair.order', 'Perbaikan', readonly=True, ondelete='cascade', index='btree_not_null')
    alert_id = fields.Many2one('clickerp.quality.alert', 'Kasus', readonly=True, ondelete='cascade', index='btree_not_null')
    company_id = fields.Many2one('res.company', required=True, readonly=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date = fields.Date('Tanggal', required=True, default=lambda s: s.env.company._clickerp_local_day(), tracking=True)
    note = fields.Char('Untuk', required=True, tracking=True)
    amount = fields.Monetary('Biaya', required=True, tracking=True, help='Isi 0 bila klaimnya memang tidak berbiaya, supaya tidak lagi tercatat belum diketahui.')

    _amount = models.Constraint('CHECK(amount >= 0)', 'Biayanya tidak boleh negatif.')

    @api.constrains('ticket_id', 'repair_id', 'alert_id', 'amount')
    def _check_source(self):
        for rec in self:
            if len([1 for name in ('ticket_id', 'repair_id', 'alert_id') if rec[name]]) != 1:
                raise ValidationError(self.env._('Ongkos dicatat dari klaimnya: buka tiketnya atau Biaya Garansi, lalu klik “Catat Ongkos”.'))

    @api.model
    def _may_add(self):
        """Yang mengerjakannya dan berhak melihat biaya. Direktur melihat biaya tetapi hanya membaca."""
        return self.env.user.has_group(COST) and self.has_access('create')

    @api.model
    def _open_new(self, source, source_id, company):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Catat Ongkos'), 'res_model': self._name, 'views': [(self.env.ref('clickerp_warranty.view_expense_quick').id, 'form')], 'target': 'new',
                'context': {f'default_{source}': source_id, 'default_company_id': company.id}}

    def action_open(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ongkos Klaim'), 'res_model': self._name, 'res_id': self.id, 'views': [(self.env.ref('clickerp_warranty.view_expense_form').id, 'form')]}
