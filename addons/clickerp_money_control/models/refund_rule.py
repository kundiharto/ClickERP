from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

RISK_ORDER = {'low': 0, 'medium': 1, 'high': 2}
WATCHED = ('sequence', 'name', 'category_id', 'max_amount', 'risk', 'type_id', 'new_account', 'extra', 'active', 'company_id')


class RefundRule(models.Model):
    """Satu baris matriks persetujuan. Baris biasa pertama yang cocok menentukan penyetujunya; baris tambahan menambah penyetuju."""
    _name = 'clickerp.refund.rule'
    _description = 'Aturan Persetujuan Pengembalian'
    _order = 'extra, sequence, id'

    name = fields.Char('Aturan', required=True)
    sequence = fields.Integer('Urutan', default=50)
    category_id = fields.Many2one('clickerp.approval.category', 'Kategori Persetujuan', ondelete='restrict', domain="[('is_refund', '=', True)]", help='Kosong = dibuatkan. Penyetujunya diisi lewat “Isi Penyetuju”.')
    max_amount = fields.Monetary('Sampai Nominal', help='0 = tanpa batas. Mata uang asing dihitung dalam mata uang perusahaan.')
    risk = fields.Selection([('medium', 'Sedang ke atas'), ('high', 'Tinggi')], 'Risiko', help='Kosong = semua tingkat risiko.')
    type_id = fields.Many2one('clickerp.refund.type', 'Jenis Pengembalian', help='Kosong = semua jenis.')
    new_account = fields.Boolean('Hanya Rekening Lain', help='Berlaku bila uangnya tidak kembali ke rekening asal.')
    extra = fields.Boolean('Tambahan', help='Semua penyetujunya wajib menyetujui, di samping penyetuju dari aturan biasa.')
    active = fields.Boolean('Aktif', default=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', help='Kosong = berlaku untuk semua perusahaan.')
    currency_id = fields.Many2one('res.currency', compute='_compute_currency_id')
    approver_names = fields.Char('Penyetuju', compute='_compute_approver_names')

    _amount = models.Constraint('CHECK (max_amount >= 0)', 'Batas nominalnya tidak boleh negatif.')

    @api.depends('company_id')
    @api.depends_context('company')
    def _compute_currency_id(self):
        for rule in self:
            rule.currency_id = (rule.company_id or self.env.company).currency_id

    @api.depends('category_id.approver_ids.user_id', 'category_id.manager_approval')
    def _compute_approver_names(self):
        for rule in self:
            category = rule.sudo().category_id
            names = ([self.env._('Atasan pengaju')] if category.manager_approval else []) + category.approver_ids.user_id.mapped('name')
            rule.approver_names = ', '.join(names) or self.env._('Belum diisi')

    def _mode(self):
        category = self.sudo().category_id
        return 'order' if category.sequential else 'all' if category.approval_minimum > 1 else 'any'

    def _matches(self, request, amount):
        self.ensure_one()
        return ((not self.type_id or self.type_id == request.type_id) and (not self.max_amount or request.company_id.currency_id.compare_amounts(amount, self.max_amount) <= 0)
                and (not self.risk or RISK_ORDER[request.risk or 'high'] >= RISK_ORDER[self.risk]) and (not self.new_account or not request.dest_origin))

    def action_open_approvers(self):
        """Penyetuju diisi di jendela kecil. Manajer Keuangan belum tentu administrator Persetujuan, jadi yang bisa ia ubah hanya kategori pengembalian."""
        self.ensure_one()
        self.check_access('write')
        wizard = self.env['clickerp.refund.approvers'].create({'rule_id': self.id, 'mode': self._mode(), 'line_ids': [
            (0, 0, {'user_id': line.user_id.id, 'sequence': line.sequence}) for line in self.sudo().category_id.approver_ids]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Penyetuju: %s', self.name), 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    @api.constrains('category_id')
    def _check_category(self):
        for rule in self:
            if not rule.sudo().category_id.is_refund:
                raise ValidationError(self.env._('Pilih kategori yang memang untuk pengembalian dana.'))

    # ------------------------------------------------------------------ riwayat
    def _facts(self):
        return {rule: {name: rule[name].display_name if rule._fields[name].type == 'many2one' else rule[name] for name in WATCHED} for rule in self}

    def _log(self, summary, **details):
        self.env['clickerp.money.event']._record(self, 'rule_changed', f'{self.name}: {summary}', company=self.company_id or self.env.company, **details)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('category_id'):
                vals['category_id'] = self.env['clickerp.approval.category'].sudo().create({
                    'name': self.env._('Pengembalian Dana — %s', vals.get('name') or '-'), 'is_refund': True, 'company_id': vals.get('company_id') or False, 'has_amount': 'optional', 'has_reference': 'optional', 'has_partner': 'optional'}).id
        rules = super().create(vals_list)
        if not self.env.context.get('install_mode'):
            for rule, facts in rules._facts().items():
                rule._log(self.env._('dibuat'), after=facts)
        return rules

    def write(self, vals):
        before = self._facts()
        result = super().write(vals)
        for rule, after in self._facts().items():
            changed = [name for name in WATCHED if before[rule][name] != after[name]]
            if changed:
                rule._log(', '.join(self._fields[name].string for name in changed), before={name: before[rule][name] for name in changed}, after={name: after[name] for name in changed})
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_logged(self):
        for rule, facts in self._facts().items():
            rule._log(self.env._('dihapus'), before=facts)


class ApprovalCategory(models.Model):
    _inherit = 'clickerp.approval.category'

    is_refund = fields.Boolean('Untuk Pengembalian Dana', readonly=True, copy=False, help='Dipakai Aturan Persetujuan pengembalian dana. Penyetujunya diatur Manajer Keuangan.')

    def write(self, vals):
        if 'is_refund' in vals and not self.env.su:
            raise AccessError(self.env._('Penanda ini diatur sistem.'))
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:
                vals.pop('is_refund', None)
        return super().create(vals_list)
