"""Uang jaminan di Prakiraan Arus Kas. Setoran yang jurnalnya masih draf dihitung keluar; yang ditunggu kembali hanya disebut, karena tanggalnya tidak pasti."""
from datetime import timedelta

from odoo import api, models

from odoo.addons.clickerp_cash_forecast.models.plan import KINDS

KINDS['bond'] = 'Jaminan tender'


class CashSources(models.AbstractModel):
    _inherit = 'clickerp.cash.sources'

    @api.model
    def _collect(self, plan, today, end):
        return [*super()._collect(plan, today, end), *self._from_bonds(plan, today)]

    @api.model
    def _from_bonds(self, plan, today):
        company, items = plan.company_id, []
        rule = self.env['clickerp.tender.bond.rule'].search([('company_id', '=', company.id)], limit=1)
        for bond in self.env['clickerp.tender.bond'].search([('company_id', '=', company.id), ('state', '!=', 'claimed')]):
            vals = dict(partner=bond.partner_id.name or '', model=bond._name, res_id=bond.id)
            waiting = bond.move_ids.filtered(lambda m: m.bond_step == 'out' and m.state == 'draft')
            amount = sum(waiting.mapped('bond_fee')) + sum(waiting.mapped('bond_deposit'))
            if amount > 0:
                items.append(self._item('bond', f'{bond._name},{bond.id},out', bond.name, -bond._local(amount), today, **vals))
            if bond.held and bond.state in ('release', 'returned', 'expired'):
                due = (bond.release_on or bond.returned_on or bond.date_end) + timedelta(days=rule.back_days)
                items.append(self._item('bond', f'{bond._name},{bond.id},back', bond.name, bond.held, due, max(due, today), counted=False, why=self.env._('Tanggal kembalinya belum pasti'), **vals))
        return items
