from odoo import api, fields, models

STEPS = [('off', 'Tidak diminta'), ('remind', 'Diingatkan'), ('required', 'Wajib')]


class ResGroups(models.Model):
    _inherit = 'res.groups'

    login_second_step = fields.Selection(STEPS, 'Kode Masuk', default='off', required=True,
                                         help='Kode sekali pakai dari aplikasi di ponsel, diminta setelah kata sandi.')

    @api.depends_context('login_rule')
    def _compute_display_name(self):
        """Di halaman Keamanan Masuk cukup nama perannya, tanpa kelompok di depannya."""
        super()._compute_display_name()
        if self.env.context.get('login_rule'):
            for group in self:
                group.display_name = group._login_label()

    def _login_label(self):
        self.ensure_one()
        special = {self.env.ref('base.group_user').id: self.env._('Semua karyawan'), self.env.ref('base.group_system').id: self.env._('Semua yang bisa membuka Pengaturan')}
        return special.get(self.id) or self.name

    @api.ormcache('self._ids')
    def _login_second_step(self):
        """Pilihan yang paling ketat di antara semua kelompok yang dimiliki."""
        steps = set(self.sudo().with_context({}).all_implied_ids.mapped('login_second_step'))
        return next((step for step in ('required', 'remind') if step in steps), 'off')

    @api.model_create_multi
    def create(self, vals_list):
        if any(vals.get('login_second_step') for vals in vals_list):
            self.env.transaction.invalidate_ormcache()
        return super().create(vals_list)

    def write(self, vals):
        if 'login_second_step' in vals:
            self.env.transaction.invalidate_ormcache()
        return super().write(vals)
