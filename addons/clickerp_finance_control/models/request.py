"""Uang keluar, jurnal manual, dan nota kredit selalu diputuskan orang lain, juga bila pengajunya tidak punya atasan."""
from markupsafe import Markup

from odoo import models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error

MONEY_MODELS = ('account.payment', 'account.batch.payment', 'account.move')


class ApprovalMixin(models.AbstractModel):
    _inherit = 'clickerp.approval.mixin'

    def _approval_details(self, reason, rows):
        """Alasan beserta rincian dokumennya, untuk penyetuju yang tidak membuka pembukuan."""
        return (Markup('<p>%s</p>') % reason if reason else Markup()) + Markup('<ul>%s</ul>') % Markup().join(Markup('<li>%s: %s</li>') % row for row in rows)

    def _approval_send(self, gate, content, amount, reason=False):
        if self._name in MONEY_MODELS:
            rows = gate.category_id._approvers_for(self.env.user, self.env.user, self._approval_company())
            if rows and all(row['user_id'] == self.env.uid for row in rows):
                raise guide_error(self.env, self.env._('Penyetujunya hanya Anda sendiri. Tambahkan orang lain di Keuangan & Akuntansi ▸ Konfigurasi ▸ Kendali Keuangan.'),
                                  'clickerp_finance_control.action_finance_control', self.env._('Buka Kendali Keuangan'))
        return super()._approval_send(gate, content, amount, reason)


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def _check_money_approver(self):
        for request in self.sudo().filtered(lambda r: r.res_model in MONEY_MODELS):
            if self.env.user in request.request_owner_id | request.create_uid:
                raise UserError(self.env._('Permintaan ini tidak bisa disetujui oleh pengajunya sendiri. Minta penyetuju lain memeriksanya.'))

    def action_approve(self):
        self._check_money_approver()
        return super().action_approve()

    def action_force_approve(self):
        self._check_money_approver()
        return super().action_force_approve()
