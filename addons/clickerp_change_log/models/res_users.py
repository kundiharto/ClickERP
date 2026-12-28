from odoo import models
from odoo.exceptions import UserError
from odoo.http import request


class ApiKeys(models.Model):
    _inherit = 'res.users.apikeys'

    def _generate(self, scope, name, expiration_date, *args, **kwargs):
        key = super()._generate(scope, name, expiration_date, *args, **kwargs)
        if self._name != 'res.users.apikeys':        # perangkat yang diingat saat masuk memakai mesin yang sama
            return key
        self.env['clickerp.change.log']._record('key', 'res.users', [{'res_id': self.env.uid, 'document': self.env.user.name, 'summary': self.env._(
            'Kunci API “%(name)s” dibuat, berlaku sampai %(end)s', name=name, end=expiration_date or self.env._('dicabut'))}])
        return key

    def _remove(self):
        rows = self._name == 'res.users.apikeys' and [{'res_id': key.user_id.id, 'document': key.user_id.name, 'summary': self.env._('Kunci API “%s” dicabut', key.name)} for key in self.sudo()]
        result = super()._remove()
        if rows:
            self.env['clickerp.change.log']._record('key', 'res.users', rows)
        return result


class IrModule(models.Model):
    _inherit = 'ir.module.module'

    def _check_keeps_log(self):
        """Mencopot modul ini menghapus seluruh catatannya. Itu pekerjaan pemilik server, bukan tombol di layar."""
        if request and 'clickerp_change_log' in (self | self.downstream_dependencies()).mapped('name'):
            raise UserError(self.env._('Log Perubahan tidak bisa dicopot dari aplikasi, supaya catatannya tidak ikut hilang.'))

    def button_uninstall(self):
        self._check_keeps_log()
        return super().button_uninstall()

    def button_immediate_uninstall(self):
        self._check_keeps_log()
        return super().button_immediate_uninstall()
