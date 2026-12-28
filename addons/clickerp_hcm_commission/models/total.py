from odoo import api, fields, models
from odoo.tools.sql import drop_view_if_exists


class HcmCommissionTotal(models.Model):
    """Jumlah komisi seluruh perusahaan per bulan, untuk pimpinan. Sengaja tanpa kolom atau hubungan ke orangnya: yang boleh membaca ini tidak mendapat hak apa pun atas rinciannya."""
    _name = 'hcm.commission.total'
    _description = 'Total Komisi'
    _auto = False
    _order = 'date_from desc'
    _rec_name = 'date_from'
    _depends = {'hcm.commission.period': ['company_id', 'date_from', 'state', 'total']}

    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date_from = fields.Date('Bulan', readonly=True)
    period_state = fields.Selection([('draft', 'Dihitung'), ('review', 'Diperiksa'), ('locked', 'Terkunci')], 'Status', readonly=True)
    total = fields.Monetary('Total Komisi', readonly=True)
    may_read = fields.Boolean(compute='_compute_may_read', search='_search_may_read')

    def init(self):
        drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute('CREATE VIEW hcm_commission_total AS (SELECT id, company_id, date_from, state AS period_state, total FROM hcm_commission_period)')

    @api.model
    def _readable_companies(self):
        return [c.id for c in self.env.user.sudo().company_ids if self.env['hcm.policy']._can('view_commission_total', c)]

    @api.depends_context('uid')
    @api.depends('company_id')
    def _compute_may_read(self):
        allowed = self._readable_companies()
        for row in self:
            row.may_read = row.company_id.id in allowed

    def _search_may_read(self, operator, value):
        if operator != 'in':
            return NotImplemented
        domain = fields.Domain('company_id', 'in', self._readable_companies())
        return domain if True in value else ~domain


class IrUiMenu(models.Model):
    _inherit = 'ir.ui.menu'

    def _load_menus_blacklist(self):
        return super()._load_menus_blacklist() + self._hcm_commission_hidden()

    def _hcm_commission_hidden(self):
        """Menu komisi yang isinya pasti kosong bagi pengguna ini. Semua karyawan boleh membaca komisinya sendiri, jadi hak modelnya saja tidak cukup untuk menyembunyikan."""
        user, ref = self.env.user, lambda name: self.env.ref(f'clickerp_hcm_commission.{name}', raise_if_not_found=False)
        root, period, total, statement = map(ref, ('menu_commission', 'menu_period', 'menu_total', 'menu_statement'))
        if self.env.su or not all((root, period, total, statement)):
            return []
        policy, companies = self.env['hcm.policy'], user.sudo().company_ids
        full = user.has_group('clickerp_payroll.group_payroll_user') or user.has_group('account.group_account_manager') or any(policy._can('approve_commission', c) for c in companies)
        hidden = total if full or not any(policy._can('view_commission_total', c) for c in companies) else self.browse()
        if not full:
            hidden |= period
            if not self.env['hcm.commission.statement'].sudo().search_count([('employee_id.user_id', '=', user.id), ('period_state', '=', 'locked')], limit=1):
                hidden |= statement
        # Tanpa sudo: daftar menu yang terlihat disimpan per kelompok hak, jadi menghitungnya dengan hak penuh mengotori simpanan itu.
        if not (self.search([('parent_id', '=', root.id)])._filter_visible_menus() - hidden):
            hidden |= root
        return hidden.ids
