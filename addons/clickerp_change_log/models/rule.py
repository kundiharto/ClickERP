"""Data apa saja yang dicatat. Daftar awalnya disusun dari yang paling sering disalahgunakan, dan bisa disesuaikan administrator."""
from odoo import api, fields, models
from odoo.api import ormcache
from odoo.exceptions import UserError

# (model, kolom, kolom yang isinya disamarkan, catat pembuatan, hanya yang diubah orang). Kolom kosong = hanya penghapusannya.
DEFAULTS = [
    ('res.users', 'login name active group_ids company_ids password totp_secret', 'password totp_secret', True, False),
    ('res.groups', 'name implied_ids user_ids', '', True, False),
    ('ir.access', 'name model_id group_id operation domain active', '', True, False),
    ('ir.config_parameter', 'key value', '', True, False),
    ('ir.actions.server', 'name model_id state code active', '', True, False),
    ('ir.module.module', 'state', '', False, False),
    ('clickerp.change.rule', 'model_id field_ids masked_ids on_create on_write on_delete people_only active', '', True, False),
    ('res.company', 'name vat currency_id tax_lock_date sale_lock_date purchase_lock_date fiscalyear_lock_date hard_lock_date restrictive_audit_trail account_use_credit_limit', '', True, False),
    ('res.partner', 'name vat active parent_id credit_limit property_payment_term_id property_supplier_payment_term_id property_account_receivable_id property_account_payable_id', '', False, True),
    ('res.partner.bank', 'account_number holder_name bank_name partner_id allow_out_payment active', '', True, False),
    ('product.template', 'name default_code list_price active type taxes_id supplier_taxes_id categ_id', '', False, True),
    ('product.product', 'standard_price lst_price active', '', False, True),
    ('product.pricelist', 'name currency_id active', '', True, True),
    ('product.pricelist.item', 'pricelist_id product_tmpl_id product_id compute_price fixed_price percent_price price_discount min_quantity date_start date_end', '', True, True),
    ('product.supplierinfo', 'partner_id product_tmpl_id price currency_id min_qty delay discount', '', True, True),
    ('product.category', 'name property_cost_method property_valuation property_account_income_categ_id property_account_expense_categ_id', '', True, True),
    ('account.account', 'code name account_type reconcile active', '', True, True),
    ('account.journal', 'name code type default_account_id bank_account_id active', '', True, True),
    ('account.tax', 'name amount amount_type type_tax_use price_include_override active', '', True, True),
    ('account.payment.term', 'name active early_discount discount_percentage', '', True, True),
    ('clickerp.approval.gate', 'model_id scope category_id min_amount window_days active', '', True, False),
    ('clickerp.approval.category', 'name approval_minimum manager_approval active', '', True, False),
    ('clickerp.approval.category.approver', 'category_id user_id required', '', True, False),
    ('clickerp.sale.control', 'payment_term_id dp_percent overdue_hold overdue_days overdue_amount credit_hold', '', False, False),
    ('hr.version', 'wage job_id department_id contract_date_start contract_date_end', 'wage', False, True),
    ('ir.cron', 'name active interval_number interval_type user_id', '', True, False),
    ('account.move', '', '', False, False), ('account.payment', '', '', False, False), ('account.bank.statement.line', '', '', False, True), ('sale.order', '', '', False, False), ('purchase.order', '', '', False, False),
    ('stock.picking', '', '', False, False), ('crm.lead', '', '', False, False), ('project.project', '', '', False, False), ('hr.employee', '', '', False, False), ('hr.payslip', '', '', False, False),
    ('hr.expense', '', '', False, False),
]
# Selalu dicatat, supaya orang tidak mematikan pencatatannya lebih dulu
LOCKED = ('clickerp.change.rule', 'res.users', 'res.groups', 'ir.access', 'ir.config_parameter', 'ir.actions.server', 'ir.cron', 'ir.module.module')
SEEN = 'clickerp_change_log.suggested'


class ChangeRule(models.Model):
    _name = 'clickerp.change.rule'
    _description = 'Data yang Dicatat'
    _order = 'locked desc, name'

    name = fields.Char('Data', related='model_id.name', store=True)
    model_id = fields.Many2one('ir.model', 'Data', required=True, ondelete='cascade', domain=[('transient', '=', False), ('abstract', '=', False)])
    model = fields.Char(related='model_id.model', store=True, index=True)
    field_ids = fields.Many2many('ir.model.fields', 'clickerp_change_rule_field_rel', string='Kolom', domain="[('model_id', '=', model_id), ('store', '=', True)]",
                                 help='Perubahan di luar kolom ini tidak dicatat.')
    masked_ids = fields.Many2many('ir.model.fields', 'clickerp_change_rule_masked_rel', string='Disamarkan', domain="[('id', 'in', field_ids)]",
                                  help='Tercatat bahwa isinya berubah, tanpa menyebut isinya.')
    on_create = fields.Boolean('Dibuat')
    on_write = fields.Boolean('Diubah', default=True)
    on_delete = fields.Boolean('Dihapus', default=True)
    people_only = fields.Boolean('Hanya oleh Orang', default=True, help='Menyala: perubahan yang ikut terjadi karena fitur lain tidak dicatat, misalnya biaya produk yang bergerak saat barang diterima.')
    active = fields.Boolean('Aktif', default=True)
    locked = fields.Boolean(compute='_compute_locked', store=True, help='Hak akses dan pengaturan log selalu dicatat.')

    _once = models.Constraint('unique(model_id)', 'Data ini sudah ada di daftar.')

    @api.depends('model_id')
    def _compute_locked(self):
        for rule in self:
            rule.locked = rule.model_id.model in LOCKED

    @api.model
    @ormcache(cache='stable')
    def _watched(self):
        """{model: aturan} dalam bentuk sederhana, dibaca di setiap penyimpanan."""
        rules = self.sudo().with_context(active_test=False).search([]).filtered(lambda rule: (rule.active or rule.locked) and rule.model in self.env)
        # Yang ikut lenyap di database saat induknya dihapus: {model induk: [(model anak, kolom)]}
        children = {}
        for rule in rules.filtered('on_delete'):
            for field in self.env[rule.model]._fields.values():
                if field.type == 'many2one' and field.store and field.ondelete == 'cascade' and not field.inherited:
                    children.setdefault(field.comodel_name, []).append((rule.model, field.name))
        watched = {rule.model: {'fields': tuple(rule.field_ids.mapped('name')), 'masked': frozenset(rule.masked_ids.mapped('name')), 'create': rule.on_create, 'write': rule.on_write,
                             'delete': rule.on_delete, 'people': rule.people_only and not rule.locked} for rule in rules}
        return {'rules': watched, 'children': children}

    def _refresh(self):
        self.env.transaction.invalidate_ormcache('stable')

    @api.model_create_multi
    def create(self, vals_list):
        rules = super().create(vals_list)
        self._refresh()
        return rules

    def write(self, vals):
        locked = self.filtered('locked')
        if locked and not self.env.su and {'active', 'model_id', 'on_write', 'on_delete', 'on_create', 'people_only', 'field_ids'} & set(vals):
            raise UserError(self.env._('%s selalu dicatat, jadi aturannya tidak bisa diubah.', ', '.join(locked.mapped('name'))))
        result = super().write(vals)
        self._refresh()
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_not_locked(self):
        if self.filtered('locked'):
            raise UserError(self.env._('%s selalu dicatat, jadi aturannya tidak bisa dihapus.', ', '.join(self.filtered('locked').mapped('name'))))

    def unlink(self):
        result = super().unlink()
        self._refresh()
        return result

    @api.model
    def _suggest(self):
        """Tambahkan saran untuk data yang modulnya sudah terpasang. Yang pernah disarankan lalu dihapus tidak dimunculkan lagi."""
        Param = self.env['ir.config_parameter'].sudo()
        seen = set((Param.get_str(SEEN) or '').split(','))
        Field, known = self.env['ir.model.fields'].sudo(), {rule.model for rule in self.sudo().with_context(active_test=False).search([])}
        for model, names, masked, created, people in DEFAULTS:
            if model not in self.env or model in seen:
                continue
            seen.add(model)
            if model in known:
                continue
            columns = Field.search([('model', '=', model), ('name', 'in', names.split())])
            self.sudo().create({'model_id': self.env['ir.model']._get_id(model), 'field_ids': [(6, 0, columns.ids)], 'masked_ids': [(6, 0, columns.filtered(lambda f: f.name in masked.split()).ids)],
                                'on_create': created, 'on_write': bool(names), 'people_only': people})
        Param.set_str(SEEN, ','.join(sorted(seen - {''})))
        return True
