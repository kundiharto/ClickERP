"""Siapa boleh melihat apa. Dipanggil di setiap pintu: layar, telusur dokumen, ekspor, target, dan laporan terkunci.

- Diri sendiri: grup Data Sendiri (otomatis untuk pengguna Penjualan).
- Tim: ketua tim penjualan untuk timnya, dan atasan di struktur organisasi untuk bawahannya.
- Seluruh perusahaan: grup Seluruh Perusahaan."""
from odoo import api, models
from odoo.exceptions import AccessError

COST_GROUP = 'clickerp_pi_core.group_pi_cost'
PREFIX = 'clickerp_sales_marketing_report.group_'


class SalesReportAccess(models.AbstractModel):
    _name = 'clickerp.sales.report.access'
    _description = 'Hak Laporan Penjualan'

    @api.model
    def _has(self, name):
        return self.env.user.has_group(PREFIX + name)

    @api.model
    def _sees_cost(self):
        return self.env.user.has_group(COST_GROUP)

    @api.model
    def _teams(self):
        """Tim penjualan yang boleh dilihat di perusahaan aktif."""
        domain = [('company_id', 'in', (False, self.env.company.id))]
        if not self._has('org'):
            domain += [('user_id', '=', self.env.uid)]
        return self.env['crm.team'].sudo().with_context(active_test=False).search(domain)

    @api.model
    def _led_user_ids(self):
        """Anggota tim yang dipimpin dan bawahan di struktur organisasi, yang memang bekerja di perusahaan aktif."""
        team_users = self.env['crm.team.member'].sudo().search([('crm_team_id', 'in', self.env['crm.team'].sudo().search(
            [('user_id', '=', self.env.uid), ('company_id', 'in', (False, self.env.company.id))]).ids)]).user_id
        users = (team_users | self.env.user.work_team_user_ids).sudo().filtered(lambda u: self.env.company in u.company_ids)
        return set(users.ids)

    @api.model
    def _sees_user(self, user_id):
        return self._has('org') or (self._has('self') and (user_id == self.env.uid or user_id in self._led_user_ids()))

    @api.model
    def _check(self, scope_type, key=False):
        """Menolak cakupan di luar hak. Perusahaan selalu perusahaan aktif pengguna, tidak pernah dari parameter."""
        if not (self._has('self') or self._has('org')):
            raise AccessError(self.env._('Anda belum punya hak membuka Laporan Penjualan. Mintalah ke admin.'))
        if self.env.company not in self.env.user.company_ids:
            raise AccessError(self.env._('Anda tidak punya akses ke perusahaan ini.'))
        allowed = {'org': lambda: self._has('org'), 'team': lambda: key in self._teams().ids, 'user': lambda: self._sees_user(key)}.get(scope_type)
        if not allowed or not allowed():
            raise AccessError(self.env._('Laporan ini di luar tim atau data Anda.'))
        return True

    @api.model
    def _check_group(self, name, message):
        if not self._has(name):
            raise AccessError(message)

    @api.model
    def _manages_target(self, scope_type, team_id=False, user_id=False):
        """Pengelola target tanpa hak seluruh perusahaan hanya mengatur tim dan orang yang dipimpinnya, bukan targetnya sendiri."""
        if not self._has('targets'):
            return False
        if self._has('org'):
            return True
        if scope_type == 'team':
            return team_id in self._teams().ids
        return scope_type == 'user' and user_id != self.env.uid and user_id in self._led_user_ids()
