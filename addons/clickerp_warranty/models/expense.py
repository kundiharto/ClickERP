from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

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
    def _agent_refusal(self, ticket):
        """Kenapa agen tanpa hak harga pokok belum bisa mencatat ongkosnya di tiket ini, atau False.

        Ongkos di tiket tanpa perbaikan membuat klaimnya tercatat ditanggung, jadi garansinya harus sudah pasti berlaku atau sedang ditangani."""
        policy = self.env['clickerp.warranty.policy']._for(ticket.company_id or self.env.company)
        if not policy.agent_expense:
            return self.env._('Ongkos garansi hanya dicatat oleh yang berhak melihat harga pokok. Manajer Layanan mengubahnya di Aturan Garansi.')
        if ticket.claim_result in ('review', 'pending', 'accepted') or ticket.warranty_state == 'valid' and not (policy.manual_rule == 'manager' and ticket._warranty_typed()):
            return False
        return self.env._('Garansi alat ini tidak berlaku atau belum diputuskan, jadi ongkosnya belum bisa dicatat sebagai ongkos garansi. Klik “Minta Perbaikan” dulu, atau tagihkan ke pelanggan.')

    def _is_agent(self):
        return not self.env.su and not self.env.user.has_group(COST)

    @api.model_create_multi
    def create(self, vals_list):
        if self._is_agent():
            usual = self.default_get(['ticket_id']).get('ticket_id')
            for ticket in self.env['clickerp.helpdesk.ticket'].browse({vals.get('ticket_id', usual) for vals in vals_list} - {False, None}):
                ticket.check_access('read')
                if refusal := self._agent_refusal(ticket.sudo()):       # sebelum disimpan: ongkosnya sendiri sudah membuat klaimnya tercatat ditanggung
                    raise UserError(refusal)
        return super().create(vals_list)

    def write(self, vals):
        if self._is_agent() and {'ticket_id', 'repair_id', 'alert_id'} & set(vals):
            raise AccessError(self.env._('Ongkosnya tidak dipindahkan ke klaim lain. Matikan “Dihitung” di sini, lalu catat di tiket yang benar.'))
        return super().write(vals)

    @api.model
    def _open_new(self, source, source_id, company):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Catat Ongkos'), 'res_model': self._name, 'views': [(self.env.ref('clickerp_warranty.view_expense_quick').id, 'form')], 'target': 'new',
                'context': {f'default_{source}': source_id, 'default_company_id': company.id}}

    def action_open(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ongkos Klaim'), 'res_model': self._name, 'res_id': self.id, 'views': [(self.env.ref('clickerp_warranty.view_expense_form').id, 'form')]}
