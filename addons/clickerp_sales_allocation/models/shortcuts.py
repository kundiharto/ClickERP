"""Dua jalan pintas di Performa dan Beban: yang paling longgar tampil paling atas, dan target yang kosong diisi dari sini."""
from odoo import api, fields, models

from odoo.addons.clickerp_sales_marketing_report.lib.periods import Period

AWAY = 1_000_000


class SalesCapacity(models.Model):
    _inherit = 'clickerp.sales.capacity'

    turn = fields.Integer('Urutan', default=0, required=True, readonly=True, copy=False, help='Disusun setiap kali daftarnya dibuka: yang bisa menerima dan paling longgar lebih dulu.')
    target_missing = fields.Boolean(compute='_compute_target_missing')

    # ------------------------------------------------------------------ urutan daftar
    @api.model
    def _open(self):
        action = super()._open()
        if not action.get('res_id'):
            self._line_up(self.env.company)
        return action

    @api.model
    def _line_up(self, company):
        """Bebannya dihitung saat dibuka dan tidak disimpan, jadi urutannya yang dicatat."""
        for rec in self.sudo().search([('company_id', '=', company.id)]):
            turn = min(round(10 * rec.used), AWAY - 1) + (0 if rec.presence == 'ready' and rec.receives else AWAY)
            if rec.turn != turn:
                rec.turn = turn

    # ------------------------------------------------------------------ target yang kosong
    @api.depends('user_id', 'company_id')
    @api.depends_context('uid')
    def _compute_target_missing(self):
        access = self.env['clickerp.sales.report.access']
        for rec in self:
            rec.target_missing = bool(rec.company_id) and access.with_company(rec.company_id)._manages_target('user', user_id=rec.user_id.id) and not rec._has_target()

    def _has_target(self):
        self.ensure_one()
        today, basis = self.company_id._clickerp_local_day(), self.env['clickerp.allocation.policy']._for(self.company_id).revenue_basis
        lines = self.env['clickerp.sales.target']._resolve(self.company_id, Period('month', today.year, today.month), 'user', self.user_id.id)['lines']
        return any(line['key'] == basis and line['target'] for line in lines)

    def action_fill_target(self):
        """Lembar bulan ini, atau yang setahun penuh, dibuka bila sudah ada. Kalau belum, formulirnya sudah terisi orang dan bulannya."""
        self.ensure_one()
        today, user = self.company_id._clickerp_local_day(), self.user_id
        sheet = self.env['clickerp.sales.target'].search([('company_id', '=', self.company_id.id), ('scope_type', '=', 'user'), ('user_id', '=', user.id), ('is_active', '=', True), ('year', '=', today.year),
                                                          ('month', 'in', (str(today.month), False))], order='month', limit=1)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Target %s', user.sudo().name), 'res_model': 'clickerp.sales.target', 'res_id': sheet.id, 'views': [(False, 'form')], 'target': 'new',
                'context': {'default_company_id': self.company_id.id, 'default_scope_type': 'user', 'default_user_id': user.id, 'default_year': today.year, 'default_month': str(today.month)}}
