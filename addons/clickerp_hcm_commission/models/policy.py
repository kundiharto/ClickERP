from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_hcm.models.policy import CONFIGURABLE, FIXED

CONFIGURABLE['approve_commission'] = 'commission'
FIXED['confirm_cost'] = 'account.group_account_manager'


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    def _commission_groups(self):
        return [g.id for x in ('account.group_account_manager', 'clickerp_payroll.group_payroll_manager') if (g := self.env.ref(x, raise_if_not_found=False))]

    setup_step = fields.Selection(selection_add=[('expense',), ('commission', 'Komisi'), ('offboarding',)], ondelete={'commission': 'set default'})
    commission_group_ids = fields.Many2many('res.groups', 'hcm_policy_commission_group_rel', string='Peran yang Menyetujui Komisi', default=_commission_groups, tracking=True)
    commission_user_ids = fields.Many2many('res.users', 'hcm_policy_commission_user_rel', string='Orang Tertentu untuk Komisi', domain="[('share', '=', False)]", tracking=True)
    commission_auto = fields.Boolean('Siapkan Komisi Tiap Awal Bulan', default=True, tracking=True, help='Komisi bulan lalu dihitung sendiri setiap hari sampai dikirim untuk diperiksa.')
    commission_new_days = fields.Integer('Pelanggan Dianggap Baru Selama (hari)', default=365, required=True, tracking=True, help='Dihitung dari faktur pertamanya. Dipakai skema Pelanggan Baru dan Pelanggan Lama.')

    _commission_days = models.Constraint('CHECK(commission_new_days >= 0)', 'Jumlah hari tidak boleh negatif.')

    @api.constrains('commission_group_ids', 'commission_user_ids')
    def _check_commission_approver(self):
        for policy in self:
            if not (policy.commission_group_ids or policy.commission_user_ids):
                raise ValidationError(self.env._('Pilih siapa yang menyetujui komisi.'))

    def _step_keys(self):
        keys = super()._step_keys()
        at = keys.index('expense') + 1
        return [*keys[:at], 'commission', *keys[at:]]

    def _summary_lines(self):
        return super()._summary_lines() + [(self.env._('Komisi'), self.env._('disetujui oleh %s', self._people('commission')))]

    def action_commission_plans(self):
        return self.env['ir.actions.act_window']._for_xml_id('clickerp_hcm_commission.action_plan')
