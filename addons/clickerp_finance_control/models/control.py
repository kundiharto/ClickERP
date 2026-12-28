"""Satu halaman untuk kendali uang. Nilainya disimpan di Gerbang Persetujuan dan di perusahaan, jadi tidak ada pengaturan ganda."""
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import formatLang

# kolom: (model, bagian, kolom nominal)
GATES = {
    'payment': ('account.payment', False, 'amount'),
    'batch': ('account.batch.payment', False, 'amount'),
    'entry': ('account.move', 'entry', 'amount_total'),
    'credit': ('account.move', 'credit_note', 'amount_total'),
}
SWITCH = {f'{key}_on': (key, 'active') for key in GATES}
LIMIT = {f'{key}_min': (key, 'min_amount') for key in GATES}
STORED = {**SWITCH, **LIMIT, 'payment_days': ('payment', 'window_days')}
SUGGESTED = {'payment': 10_000_000, 'batch': 0, 'entry': 10_000_000, 'credit': 5_000_000}


class FinanceControl(models.Model):
    _name = 'clickerp.finance.control'
    _description = 'Kendali Keuangan'
    _inherit = ['mail.thread']
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    currency_id = fields.Many2one(related='company_id.currency_id')
    payment_on = fields.Boolean('Pembayaran Satuan', compute='_compute_gates', inverse='_inverse_gates')
    payment_min = fields.Monetary('Mulai dari', compute='_compute_gates', inverse='_inverse_gates', help='0 = semua pembayaran keluar.')
    payment_days = fields.Integer('Gabungkan Selama', compute='_compute_gates', inverse='_inverse_gates',
                                  help='Pembayaran ke penerima yang sama dalam sekian hari dijumlahkan, supaya tidak bisa dipecah agar lolos. 0 = dinilai sendiri-sendiri.')
    batch_on = fields.Boolean('Pembayaran Batch', compute='_compute_gates', inverse='_inverse_gates')
    batch_min = fields.Monetary('Mulai dari (Batch)', compute='_compute_gates', inverse='_inverse_gates', help='0 = semua batch keluar.')
    entry_on = fields.Boolean('Jurnal Manual', compute='_compute_gates', inverse='_inverse_gates')
    entry_min = fields.Monetary('Mulai dari (Jurnal)', compute='_compute_gates', inverse='_inverse_gates', help='Total debitnya. 0 = semua jurnal manual.')
    credit_on = fields.Boolean('Nota Kredit Pelanggan', compute='_compute_gates', inverse='_inverse_gates')
    credit_min = fields.Monetary('Mulai dari (Nota Kredit)', compute='_compute_gates', inverse='_inverse_gates', help='0 = semua nota kredit.')
    category_id = fields.Many2one('clickerp.approval.category', compute='_compute_approvers')
    approver_ids = fields.Many2many('res.users', string='Penyetuju', compute='_compute_approvers')
    audit_on = fields.Boolean('Riwayat Jurnal Tidak Bisa Dihapus', compute='_compute_audit_on', inverse='_inverse_audit_on',
                              help='Jurnal yang pernah diposting tidak bisa dihapus, hanya dibatalkan, dan catatan perubahannya tidak bisa dihilangkan.')
    credit_mode = fields.Selection([('off', 'Tidak diperiksa'), ('warn', 'Beri peringatan'), ('hold', 'Tahan sampai disetujui')], 'Batas Kredit Pelanggan', compute='_compute_credit_mode')
    can_edit = fields.Boolean(compute='_compute_can_edit')
    all_off = fields.Boolean(compute='_compute_gates')

    _company_unique = models.Constraint('unique(company_id)', 'Perusahaan ini sudah punya halaman Kendali Keuangan.')

    @api.depends('company_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Kendali Keuangan')

    @api.depends_context('uid')
    def _compute_can_edit(self):
        self.can_edit = self.env.user.has_group('base.group_system')

    # ------------------------------------------------------------------ gerbang
    def _gate(self, key, create=False):
        self.ensure_one()
        model, scope, amount = GATES[key]
        Gate = self.env['clickerp.approval.gate'].sudo().with_context(active_test=False)
        gate = Gate.search([('model_id.model', '=', model), ('scope', '=', scope), ('company_id', 'in', (self.company_id.id, False))], order='company_id', limit=1)
        if gate or not create:
            return gate
        return Gate.create({'model_id': self.env['ir.model']._get_id(model), 'scope': scope, 'amount_field': amount, 'active': False, 'company_id': self.company_id.id,
                            'category_id': self._category().id})

    def _category(self):
        """Kategori yang dipakai gerbang perusahaan ini; perusahaan baru mendapat kategorinya sendiri."""
        self.ensure_one()
        for key in GATES:
            if category := self._gate(key).category_id:
                return category
        main = self.env.ref('clickerp_roles.category_transaction', raise_if_not_found=False)
        if main and main.sudo().company_id in (self.company_id, self.env['res.company']):
            return main.sudo()
        return self.env['clickerp.approval.category'].sudo().create({'name': self.env._('Persetujuan Transaksi'), 'company_id': self.company_id.id, 'sequence': 100,
                                                                     'has_amount': 'optional', 'has_reference': 'optional', 'has_document': 'optional'})

    @api.depends('company_id')
    def _compute_gates(self):
        for rec in self:
            gates = {key: rec._gate(key) for key in GATES}
            for name, (key, column) in STORED.items():
                rec[name] = gates[key][column]
            rec.all_off = not any(gate.active for gate in gates.values())

    def _inverse_gates(self):
        """Dikerjakan di `write`, supaya hanya yang diubah yang ditulis."""

    @api.depends('company_id')
    def _compute_approvers(self):
        for rec in self:
            rec.category_id = (rec._gate('payment') or rec._gate('batch')).category_id
            rec.approver_ids = rec.category_id.sudo().approver_ids.user_id

    # ------------------------------------------------------------------ jejak audit dan batas kredit
    @api.depends('company_id.restrictive_audit_trail')
    def _compute_audit_on(self):
        for rec in self:
            rec.audit_on = rec.company_id.sudo().restrictive_audit_trail

    def _inverse_audit_on(self):
        """Dikerjakan di `write`."""

    @api.depends('company_id')
    def _compute_credit_mode(self):
        for rec in self:
            control = self.env['clickerp.sale.control']._for(rec.company_id)
            rec.credit_mode = control.credit_mode or ('warn' if rec.company_id.sudo().account_use_credit_limit else 'off')

    # ------------------------------------------------------------------ menyimpan
    def write(self, vals):
        chosen = [name for name in [*STORED, 'audit_on'] if name in vals]
        if not chosen:
            return super().write(vals)
        self.check_access('write')
        for rec in self:
            before = {name: rec._shown(name) for name in chosen}
            by_gate = {}
            for name in chosen:
                if name in STORED:
                    key, column = STORED[name]
                    if column != 'active' and vals[name] < 0:
                        raise ValidationError(self.env._('Batas dan jumlah hari tidak boleh negatif.'))
                    by_gate.setdefault(key, {})[column] = vals[name]
            for key, values in by_gate.items():
                gate = rec._gate(key, create=True)
                if values.get('active') and not gate.active and not (gate.category_id.approver_ids or gate.category_id.manager_approval):
                    raise UserError(self.env._('Penyetujunya belum diisi. Klik “Atur Penyetuju” dulu, supaya tidak ada transaksi yang tertahan tanpa ada yang bisa memutuskan.'))
                gate.write(values)
            if 'audit_on' in vals:
                rec.company_id.sudo().restrictive_audit_trail = vals['audit_on']
            rec.invalidate_recordset()
            changes = [(rec._fields[name].string, before[name], rec._shown(name)) for name in chosen if before[name] != rec._shown(name)]
            if changes:
                rec.sudo().message_post(body='\n'.join(f'{label}: {old} → {new}' for label, old, new in changes), author_id=self.env.user.partner_id.id)
        rest = {name: value for name, value in vals.items() if name not in chosen}
        return super().write(rest) if rest else True

    def _shown(self, name):
        value, field = self[name], self._fields[name]
        if field.type == 'boolean':
            return self.env._('menyala') if value else self.env._('mati')
        return formatLang(self.env, value, currency_obj=self.currency_id) if field.type == 'monetary' else str(value)

    # ------------------------------------------------------------------ tombol
    @api.model
    def action_open_current(self):
        record = self.sudo().search([('company_id', '=', self.env.company.id)], limit=1) or self.sudo().create({'company_id': self.env.company.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kendali Keuangan'), 'res_model': self._name, 'res_id': record.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def action_suggested(self):
        """Nyalakan semuanya dengan batas yang disarankan. Batas yang sudah diisi sendiri tidak ditimpa."""
        self.ensure_one()
        vals = {'audit_on': True, 'payment_days': self.payment_days or 1}
        for key, amount in SUGGESTED.items():
            vals[f'{key}_on'] = True
            if not self[f'{key}_on'] and not self[f'{key}_min']:
                vals[f'{key}_min'] = amount
        return self.write(vals)

    def action_open_approvers(self):
        self.ensure_one()
        category = self.category_id or self.sudo()._category()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Penyetuju'), 'res_model': category._name, 'res_id': category.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def action_open_credit(self):
        self.ensure_one()
        return self.env['clickerp.sale.control'].with_company(self.company_id).action_open_current()
