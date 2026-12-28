from odoo import models


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _voucher_people(self):
        """Nama untuk kolom tanda tangan. Penyetujunya terisi bila jurnal ini disetujui lewat Persetujuan."""
        self.ensure_one()
        move, approved = self.sudo(), ''
        if 'clickerp.approval.request' in self.env and hasattr(move, '_approval_requests'):
            request = move._approval_requests()[:1]
            if move._approval_state() == 'approved':      # yang isinya berubah sesudahnya belum disetujui
                approved = ', '.join(request.approver_ids.filtered(lambda line: line.status == 'approved').user_id.mapped('name'))
        return {'made': move.create_uid.name if not move.create_uid._is_superuser() else self.env._('Dibuat aplikasi'), 'approved': approved}
