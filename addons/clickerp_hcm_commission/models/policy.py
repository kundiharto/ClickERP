from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_hcm.models.policy import CONFIGURABLE, FIXED

CONFIGURABLE['approve_commission'] = 'commission'
CONFIGURABLE['view_commission_total'] = 'commission_total'
FIXED['confirm_cost'] = 'account.group_account_manager'


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    def _commission_groups(self):
        return [g.id for x in ('account.group_account_manager', 'clickerp_payroll.group_payroll_manager') if (g := self.env.ref(x, raise_if_not_found=False))]

    setup_step = fields.Selection(selection_add=[('expense',), ('commission', 'Komisi'), ('offboarding',)], ondelete={'commission': 'set default'})
    commission_group_ids = fields.Many2many('res.groups', 'hcm_policy_commission_group_rel', string='Peran yang Menyetujui Komisi', default=_commission_groups, tracking=True)
    commission_user_ids = fields.Many2many('res.users', 'hcm_policy_commission_user_rel', string='Orang Tertentu untuk Komisi', domain="[('share', '=', False)]", tracking=True)
    commission_auto = fields.Boolean('Siapkan Komisi Tiap Awal Bulan', default=True, tracking=True, help='Komisi bulan lalu dihitung sendiri setiap hari sampai dikirim untuk diperiksa.')
    commission_leaver_credit = fields.Selection([('seller', 'Penjual asal'), ('heir', 'Penerusnya')], 'Faktur Belum Lunas Saat Penjualnya Keluar', default='seller', required=True, tracking=True,
                                                help='Milik siapa omzet dan komisinya bila faktur itu lunas setelah penjualnya keluar. Penagihannya selalu pindah ke penerus. Pembagian untuk satu faktur tetap bisa diatur di Pembagian Komisi.')
    commission_new_days = fields.Integer('Pelanggan Dianggap Baru Selama (hari)', default=365, required=True, tracking=True, help='Dihitung dari faktur pertamanya. Dipakai skema Pelanggan Baru dan Pelanggan Lama.')

    commission_total_group_ids = fields.Many2many('res.groups', 'hcm_policy_commission_total_group_rel', string='Peran yang Membaca Total Komisi', tracking=True,
                                                  help='Misalnya Direktur atau Pemilik. Yang terbaca hanya jumlah seluruh perusahaan per bulan, bukan siapa mendapat berapa. Bila penerimanya hanya satu orang, totalnya sama dengan komisi orang itu. Kosong berarti tidak ada dan menunya tidak tampil.')
    commission_total_user_ids = fields.Many2many('res.users', 'hcm_policy_commission_total_user_rel', string='Orang Tertentu untuk Total Komisi', domain="[('share', '=', False)]", tracking=True)
    commission_exempt_user_ids = fields.Many2many('res.users', 'hcm_policy_commission_exempt_rel', string='Penjual Tanpa Komisi', domain="[('share', '=', False)]", tracking=True,
                                                  help='Fakturnya tidak lagi disebut belum berkomisi. Hanya tanda: bila ia masuk skema komisi, komisinya tetap dihitung.')

    _commission_days = models.Constraint('CHECK(commission_new_days >= 0)', 'Jumlah hari tidak boleh negatif.')

    def write(self, vals):
        res = super().write(vals)
        if {'commission_group_ids', 'commission_user_ids', 'commission_total_group_ids', 'commission_total_user_ids'} & set(vals):
            self.env.transaction.invalidate_ormcache()      # menu komisi mengikuti pilihan ini, dan daftar menu disimpan per pengguna
        return res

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
        return super()._summary_lines() + [(self.env._('Komisi'), self.env._('disetujui oleh %s', self._people('commission'))), (self.env._('Total komisi dibaca oleh'), self._people('commission_total'))]

    def action_commission_plans(self):
        return self.env['ir.actions.act_window']._for_xml_id('clickerp_hcm_commission.action_plan')
