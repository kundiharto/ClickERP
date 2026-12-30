"""Pencocokan tagihan vendor ↔ Persetujuan, Pembayaran Batch, dan rekonsiliasi manual."""
import hashlib
import json

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error

KEYS = {'match_requested_key', 'match_approved_key'}


class AccountMove(models.Model):
    _name = 'account.move'
    _inherit = ['account.move', 'clickerp.approval.mixin']

    # Sidik isi tagihan saat pengecualian diajukan dan disetujui. Isinya berubah = pengecualian gugur.
    match_requested_key = fields.Char(copy=False, readonly=True, groups='base.group_system')
    match_approved_key = fields.Char(copy=False, readonly=True, groups='base.group_system')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(KEYS & set(vals) for vals in vals_list):
            raise guide_error(self.env, self.env._('Pengecualian pencocokan hanya bisa diberikan lewat Persetujuan.'),
                              'clickerp_approvals.action_request_mine', self.env._('Buka Permintaan Saya'), operation='read', kind=AccessError)
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and KEYS & set(vals):
            raise guide_error(self.env, self.env._('Pengecualian pencocokan hanya bisa diberikan lewat Persetujuan.'),
                              'clickerp_approvals.action_request_mine', self.env._('Buka Permintaan Saya'), operation='read', kind=AccessError)
        return super().write(vals)

    def _match_key(self):
        self.ensure_one()
        lines = self.invoice_line_ids.filtered(lambda l: l.display_type == 'product').sorted('id')
        content = [self.partner_id.id, self.currency_id.id, [
            [l.purchase_line_id.id, l.product_id.id, l.product_uom_id.id, round(l.quantity, 6), round(l.price_unit, 6), round(l.discount, 6), round(l.price_subtotal, 6)]
            for l in lines]]
        return hashlib.sha256(json.dumps(content).encode()).hexdigest()

    # ------------------------------------------------------------------ persetujuan
    def _approval_requests(self):
        category = self._approval_gate().category_id
        return super()._approval_requests().filtered(lambda r: r.category_id == category)

    def _approval_state(self):
        state = super()._approval_state()
        if self._approval_scope():     # jurnal manual dan nota kredit punya gerbangnya sendiri
            return state
        move = self.sudo()
        return 'none' if state == 'approved' and move.match_approved_key != move._match_key() else state

    def _match_exception_granted(self):
        gate = self._approval_gate()
        if not gate:
            return super()._match_exception_granted()
        return not self._approval_required() or self._approval_state() == 'approved'

    def _match_payment_open(self):
        # Sudah dibayar tetapi batch-nya belum dikirim ke bank: uangnya masih bisa ditahan.
        move = self.sudo()
        return super()._match_payment_open() or 'draft' in (move.matched_payment_ids | move._get_reconciled_payments()).batch_payment_id.mapped('state')

    @api.depends_context('uid')
    @api.depends('match_requested_key', 'match_approved_key')
    def _compute_match_hold(self):
        super()._compute_match_hold()

    def action_request_approval(self):
        self.ensure_one()
        if self._approval_scope():
            return super().action_request_approval()
        if not self.sudo().match_hold:
            raise UserError(self.env._('Pembayaran tagihan ini tidak ditahan, jadi tidak perlu pengecualian.'))
        gate = self._approval_gate()
        category = gate.category_id
        rows = category._approvers_for(self.env.user, self.env.user, self.company_id) if category else []
        mine = [row for row in rows if row['user_id'] == self.env.uid]   # masih penyetuju karena tidak punya atasan
        if gate and not category.approver_ids and not category.manager_approval:
            raise guide_error(self.env, self.env._('Penyetuju pengecualian belum diisi. Isi pada kategori “%s” di Persetujuan ▸ Konfigurasi ▸ Kategori Persetujuan.', category.name),
                              'clickerp_approvals.action_category', self.env._('Buka Kategori Persetujuan'), res_id=category.id)
        if mine and (len(mine) == len(rows) or mine[0]['required']):
            raise UserError(self.env._('Anda sendiri penyetujunya dan belum punya atasan di data karyawan, jadi pengecualian ini harus diajukan oleh rekan lain.'))
        action = super().action_request_approval()
        move = self.sudo()
        move.match_requested_key = move._match_key()
        issues = (move.match_issues or self.env._('Tagihan ini tidak punya order pembelian.')).splitlines()
        self.env[action['res_model']].sudo().browse(action['res_id']).write({
            'name': self.env._('Pengecualian tagihan %(bill)s dari %(vendor)s', bill=move.name, vendor=move.partner_id.display_name),
            'partner_id': move.partner_id.id,
            'reason': Markup('<p>%s</p><ul>%s</ul>') % (
                self.env._('Minta tagihan %s tetap boleh dibayar walau tidak cocok:', move.name),
                Markup().join(Markup('<li>%s</li>') % issue for issue in issues))})
        return action

    def _clickerp_on_approval(self, request, state):
        move = self.sudo()
        if state == 'approved' and not move._approval_scope() and request.category_id == move._approval_gate().category_id:
            request._check_match_approver()
            if move.match_requested_key != move._match_key():
                raise UserError(self.env._('Isi tagihan %s berubah sejak diajukan. Tolak permintaan ini, lalu minta diajukan ulang.', move.name))
            move.match_approved_key = move.match_requested_key
        return super()._clickerp_on_approval(request, state)


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def _check_match_approver(self):
        """Pengecualian pencocokan tagihan, jurnal manual, dan nota kredit tidak boleh diputuskan oleh pengajunya, juga lewat setujui paksa."""
        for request in self.sudo().filtered(lambda r: r.res_model == 'account.move'):
            if self.env.user in request.request_owner_id | request.create_uid:
                raise UserError(self.env._('Permintaan ini tidak bisa disetujui oleh pengajunya sendiri. Minta penyetuju lain memeriksanya.'))

    def action_approve(self):
        self._check_match_approver()
        return super().action_approve()

    def action_force_approve(self):
        self._check_match_approver()
        return super().action_force_approve()


class AccountBatchPayment(models.Model):
    _inherit = 'account.batch.payment'

    def _match_check_payments(self):
        self.sudo().filtered(lambda b: b.batch_type == 'outbound').payment_ids.reconciled_bill_ids._match_check_hold()

    def validate_batch(self):
        self._match_check_payments()
        return super().validate_batch()

    def action_generate_file(self):
        self._match_check_payments()
        return super().action_generate_file()


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    def action_clickerp_reconcile_selected(self):
        """Memotong tagihan dengan nota kredit tetap boleh; melunasinya dengan pembayaran atau uang muka tidak."""
        bills = self.move_id.filtered(lambda m: m.move_type in ('in_invoice', 'in_receipt'))
        if (self.move_id - bills).filtered(lambda m: m.move_type != 'in_refund'):
            bills._match_check_hold()
        return super().action_clickerp_reconcile_selected()
