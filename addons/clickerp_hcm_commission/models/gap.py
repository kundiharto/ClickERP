from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error

REASONS = [('no_seller', 'Fakturnya tidak bernama penjual'), ('no_employee', 'Belum punya data karyawan'), ('no_plan', 'Belum masuk skema komisi'),
           ('mismatch', 'Skemanya tidak berlaku untuk tanggal atau jenis pelanggan faktur ini')]


class HcmCommissionGap(models.Model):
    """Faktur lunas yang belum menghasilkan komisi, satu baris per penjual dan sebabnya. Disusun ulang setiap kali periodenya dihitung."""
    _name = 'hcm.commission.gap'
    _description = 'Faktur Belum Berkomisi'
    _order = 'invoice_count desc, id'

    period_id = fields.Many2one('hcm.commission.period', 'Periode', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='period_id.company_id', store=True, index=True)
    period_state = fields.Selection(related='period_id.state', string='Status Periode')
    user_id = fields.Many2one('res.users', 'Akun Penjual', readonly=True, ondelete='cascade')
    employee_id = fields.Many2one('hr.employee', 'Karyawan', readonly=True, ondelete='cascade')
    seller = fields.Char('Penjual', compute='_compute_seller', compute_sudo=True)
    reason = fields.Selection(REASONS, 'Sebab', required=True, readonly=True)
    invoice_ids = fields.Many2many('account.move', 'hcm_commission_gap_invoice_rel', string='Faktur', readonly=True, groups='account.group_account_readonly,account.group_account_invoice')
    invoice_count = fields.Integer('Jumlah Faktur', compute='_compute_invoices', compute_sudo=True, store=True)
    invoice_refs = fields.Char('Nomor Faktur', compute='_compute_invoices', compute_sudo=True, store=True)

    @api.depends('user_id.name', 'employee_id.name')
    def _compute_seller(self):
        for gap in self:
            gap.seller = gap.employee_id.name or gap.user_id.name or self.env._('Tanpa penjual')

    @api.depends('invoice_ids')
    def _compute_invoices(self):
        for gap in self:
            names = gap.invoice_ids.mapped('name')
            gap.invoice_count = len(names)
            gap.invoice_refs = ', '.join(names[:5]) + (self.env._(' dan %s lainnya', len(names) - 5) if len(names) > 5 else '')

    def _window(self, name, model, domain=None, res_id=False, **context):
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'res_id': res_id, 'domain': domain or [], 'context': context,
                'views': [[False, 'form']] if res_id else [[False, 'list'], [False, 'form']], 'view_mode': 'form' if res_id else 'list,form'}

    def action_invoices(self):
        self.ensure_one()
        return self._window(self.env._('Faktur %s', self.seller), 'account.move', [('id', 'in', self.sudo().invoice_ids.ids)])

    def action_complete(self):
        """Buka langsung data yang kurang."""
        self.ensure_one()
        if self.reason == 'no_seller':
            return self.action_invoices()
        if self.reason == 'no_employee':
            # Bisa jadi data karyawannya sudah ada dan hanya belum dihubungkan; membuat yang baru justru menggandakannya.
            loose = self.env['hr.employee'].sudo().search([('company_id', '=', self.company_id.id), ('user_id', '=', False), ('name', '=ilike', self.user_id.sudo().name)], limit=2)
            return self._window(self.env._('Data Karyawan'), 'hr.employee', [('company_id', '=', self.company_id.id), ('user_id', '=', False)], res_id=loose.id if len(loose) == 1 else False,
                                default_user_id=self.user_id.id, default_name=self.user_id.sudo().name, default_company_id=self.company_id.id)
        plans = self.env['hcm.commission.plan'].sudo().search([('company_id', '=', self.company_id.id)])
        if self.reason == 'mismatch':
            plans = plans.filtered(lambda p: p._names(self.employee_id.sudo())) or plans
        return self._window(self.env._('Skema Komisi'), 'hcm.commission.plan', [('id', 'in', plans.ids)], res_id=plans.id if len(plans) == 1 else False, default_employee_ids=self.employee_id.ids)

    def action_exempt(self):
        """Ditandai sekali, berlaku untuk bulan-bulan berikutnya. Bisa dicabut di Kebijakan SDM, tab Komisi."""
        self.ensure_one()
        self.check_access('read')
        if not (self.env.user.has_group('hr.group_hr_manager') or self.env.user.has_group('clickerp_payroll.group_payroll_manager')):
            raise UserError(self.env._('Penjual tanpa komisi hanya bisa ditandai Manajer SDM atau pengelola gaji.'))
        if not self.user_id:
            raise UserError(self.env._('Baris ini tidak bernama penjual. Klik “Lengkapi” untuk mengisi penjual di fakturnya.'))
        if self.period_state != 'draft':
            raise guide_error(self.env, self.env._('Periode ini sudah dikirim atau terkunci. Tandai penjualnya di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM, tab Komisi.'),
                              'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'))
        self.env['hcm.policy']._for(self.company_id).commission_exempt_user_ids = [(4, self.user_id.id)]
        rows = self.sudo().search([('user_id', '=', self.user_id.id), ('company_id', '=', self.company_id.id), ('period_id.state', '=', 'draft')])
        for period in rows.period_id:
            period.message_post(body=self.env._('%(who)s menandai %(seller)s tidak berkomisi.', who=self.env.user.name, seller=self.seller))
        rows.unlink()
        return True
