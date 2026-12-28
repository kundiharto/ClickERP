from datetime import timedelta

from odoo import fields, models

from ..lib.periods import Period


class MyWork(models.AbstractModel):
    _inherit = 'clickerp.my.work'

    def _documents(self, taken):
        return super()._documents(taken) + self._next_month_targets()

    def _next_month_targets(self):
        """Target bulan depan yang masih kosong, untuk Manajer Penjualan. Perusahaan yang belum pernah memakai target tidak diingatkan."""
        access, user = self.env['clickerp.sales.report.access'], self.env.user
        if not (user.has_group('sales_team.group_sale_manager') and access._has('targets') and access._has('org')):
            return []
        today = fields.Date.context_today(self)
        this, start = Period.containing(today), self.env['clickerp.sales.report.policy']._for(self.env.company).target_remind_day
        if not start or today.day < min(start, this.last_day.day):
            return []
        coming, Target = Period.containing(this.end), self.env['clickerp.sales.target']
        active = [('company_id', '=', self.env.company.id), ('is_active', '=', True)]
        # Target setahun penuh juga berlaku untuk bulan depan.
        if not Target.search_count(active, limit=1) or Target.search_count([*active, ('year', '=', coming.year), ('month', 'in', (str(coming.number), False))], limit=1):
            return []
        row = {'sub': 'Salin target terakhir, lalu sesuaikan angkanya', 'action': {
            **self.env['ir.actions.act_window']._for_xml_id('clickerp_sales_marketing_report.action_target_copy'), 'views': [(False, 'form')],
            'context': {'default_to_year': coming.year, 'default_to_month': str(coming.number)}}}
        if not Target.search_count([*active, ('month', '!=', False)], limit=1):     # hanya memakai target setahun, jadi tidak ada bulan yang bisa disalin
            row = {'sub': 'Buat target untuk periode berikutnya', 'action': self.env['ir.actions.act_window']._for_xml_id('clickerp_sales_marketing_report.action_target')}
        return [self._item('document', 'clickerp.sales.target-next', f'Target {coming.label} belum diisi', coming.start - timedelta(days=1), origin='Target Penjualan',
                           model='clickerp.sales.target', res_id=False, **row)]
