from odoo import api, fields, models
from odoo.exceptions import UserError

TYPES = [('earned', 'Komisi'), ('clawback', 'Ditarik Kembali'), ('adjustment', 'Penyesuaian')]
HELD = ('estimated', 'unavailable')
BY_HAND = {'employee_id', 'amount', 'note', 'period_id', 'date'}


class HcmCommissionEntry(models.Model):
    _name = 'hcm.commission.entry'
    _description = 'Rincian Komisi'
    _order = 'employee_id, date, id'

    period_id = fields.Many2one('hcm.commission.period', 'Periode', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='period_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    period_state = fields.Selection(related='period_id.state', string='Status Periode')
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, ondelete='restrict')
    entry_type = fields.Selection(TYPES, 'Jenis', required=True, default='adjustment', readonly=True)
    source_invoice_id = fields.Many2one('account.move', 'Dokumen Sumber', index=True, ondelete='restrict', readonly=True, groups='account.group_account_readonly,account.group_account_invoice')
    invoice_ref = fields.Char('Faktur', compute='_compute_invoice_ref', compute_sudo=True, store=True)
    date = fields.Date('Tanggal', required=True, default=fields.Date.context_today)
    plan_id = fields.Many2one('hcm.commission.plan', 'Skema', readonly=True, ondelete='restrict')
    base = fields.Monetary('Dasar', readonly=True)
    share = fields.Float('Bagian (%)', readonly=True, default=100)
    rate = fields.Float('Tarif Rata-Rata (%)', digits=(6, 3), readonly=True)
    amount = fields.Monetary('Komisi')
    cost_status = fields.Selection([('available', 'Pasti'), ('estimated', 'Perkiraan'), ('unavailable', 'Belum Ada'), ('confirmed', 'Dipastikan Keuangan')], 'Kepastian Dasar', default='available', required=True, readonly=True)
    confirmed_base = fields.Monetary('Dasar Menurut Keuangan', copy=False)
    confirmed_by_id = fields.Many2one('res.users', 'Dipastikan Oleh', readonly=True, copy=False)
    note = fields.Char('Keterangan')
    snapshot = fields.Json('Aturan Saat Dihitung', readonly=True)

    # Satu faktur, satu orang, satu jenis: komisi yang sama tidak mungkin terbayar dua kali.
    _once = models.UniqueIndex('(source_invoice_id, employee_id, entry_type) WHERE source_invoice_id IS NOT NULL', 'Komisi untuk faktur, karyawan, dan jenis ini sudah tercatat.')

    @api.depends('source_invoice_id')
    def _compute_invoice_ref(self):
        for entry in self:
            move = entry.source_invoice_id
            entry.invoice_ref = f'{move.name} · {move.commercial_partner_id.name or ""}' if move else False

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:      # yang dibuat orang hanya penyesuaian, dan selalu beralasan
                for name in set(vals) - BY_HAND:
                    del vals[name]
                vals['entry_type'] = 'adjustment'
                if not (vals.get('note') or '').strip():
                    raise UserError(self.env._('Tulis keterangan penyesuaiannya.'))
        entries = super().create(vals_list)
        entries._check_open()
        if not self.env.su:
            entries.period_id.sudo()._price()
        return entries

    def write(self, vals):
        if not self.env.su:
            self._check_open()
            allowed = {'confirmed_base'} if self.filtered(lambda e: e.entry_type != 'adjustment') else {'employee_id', 'amount', 'note', 'date'}
            if set(vals) - allowed:
                raise UserError(self.env._('Komisi yang dihitung dari faktur tidak diubah langsung. Tambahkan baris penyesuaian.'))
            if 'confirmed_base' in vals:
                self._check_finance()
        res = super().write(vals)
        if not self.env.su and {'amount', 'employee_id'} & set(vals):
            self.period_id.sudo()._price()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_open(self):
        self._check_open()
        if not self.env.su and self.filtered(lambda e: e.entry_type != 'adjustment'):
            raise UserError(self.env._('Komisi yang dihitung dari faktur tidak bisa dihapus.'))

    def _check_open(self):
        if self.period_id.sudo().filtered(lambda p: p.state != 'draft'):
            raise UserError(self.env._('Periode komisi ini sedang diperiksa atau sudah terkunci.'))

    def _check_finance(self):
        if not self.env['hcm.policy']._can('confirm_cost'):
            raise UserError(self.env._('Dasar komisi dipastikan oleh Manajer Keuangan.'))
        if self.employee_id.sudo().filtered(lambda e: e.user_id == self.env.user):
            raise UserError(self.env._('Komisi Anda sendiri dipastikan orang lain.'))

    def action_confirm_cost(self):
        self._check_finance()
        self._check_open()
        for entry in self.filtered(lambda e: e.cost_status in HELD):
            if entry.cost_status == 'unavailable' and not entry.confirmed_base:
                raise UserError(self.env._('Isi dulu Dasar Menurut Keuangan untuk %s.', entry.sudo().invoice_ref))
            base = entry.confirmed_base or entry.base
            entry.sudo().write({'cost_status': 'confirmed', 'confirmed_base': base, 'base': base, 'confirmed_by_id': self.env.uid})
        self.period_id.sudo()._price()
        return True
