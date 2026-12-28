"""Pengajuan syarat khusus: termin, DP, dan MOQ suatu penawaran, diputuskan sekali lewat Persetujuan ClickERP.

Persetujuan tidak mengubah isi penawaran; ia hanya membuka penahannya selama pelanggan, nilai, dan syaratnya tidak lebih berisiko dari yang disetujui.
Untuk pesanan yang sudah dikonfirmasi, yang diajukan adalah termin baru, dan termin itu langsung dipakai pesanan begitu disetujui."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_compare

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .control import APPROVER

STATES = [('pending', 'Menunggu Keputusan'), ('approved', 'Disetujui'), ('rejected', 'Ditolak'), ('cancelled', 'Dibatalkan'),
          ('invalidated', 'Tidak Berlaku Lagi')]
APPROVER_WRITABLE = {'decision_note', 'pair_decision_note', 'message_follower_ids', 'activity_ids', 'message_ids', 'message_main_attachment_id'}


class SaleException(models.Model):
    _name = 'clickerp.sale.exception'
    _description = 'Pengajuan Syarat Khusus'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'pi.sourcing.approvable']
    _order = 'id desc'

    order_id = fields.Many2one('sale.order', 'Penawaran', required=True, readonly=True, index=True, ondelete='cascade')
    order_name = fields.Char('Nomor Penawaran', related='order_id.name', related_sudo=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True)
    currency_id = fields.Many2one('res.currency', required=True, readonly=True)
    partner_id = fields.Many2one('res.partner', 'Pelanggan', readonly=True, ondelete='restrict')
    submitter_id = fields.Many2one(string='Pemohon')
    amount_total = fields.Monetary('Total Penawaran', readonly=True, help='Persetujuan gugur bila totalnya naik di atas angka ini.')
    summary = fields.Text('Yang Diminta', readonly=True)
    terms_needed = fields.Boolean('Termin atau DP', readonly=True)
    standard_term = fields.Char('Termin Standar', readonly=True)
    standard_days = fields.Integer('Lunas Standar (hari)', readonly=True)
    standard_dp = fields.Float('DP Standar', readonly=True)
    term_name = fields.Char('Termin Diminta', readonly=True)
    term_days = fields.Integer('Lunas Diminta (hari)', readonly=True)
    after_confirm = fields.Boolean('Setelah Konfirmasi', readonly=True, help='Diajukan dari pesanan yang sudah dikonfirmasi.')
    new_term_id = fields.Many2one('account.payment.term', 'Termin Baru', readonly=True, ondelete='restrict')
    dp_percent = fields.Float('DP Diminta', readonly=True)
    overdue_needed = fields.Boolean('Tunggakan', readonly=True, help='Pelanggan menunggak melewati batas di Kendali Penjualan saat pengajuan dibuat.')
    credit_needed = fields.Boolean('Batas Kredit', readonly=True, help='Piutang pelanggan beserta penawaran ini melewati batas kreditnya saat pengajuan dibuat.')
    line_ids = fields.One2many('clickerp.sale.exception.line', 'exception_id', 'Di Bawah Minimum', readonly=True)
    company_currency_id = fields.Many2one(related='company_id.currency_id', string='Mata Uang Perusahaan')
    partner_due = fields.Monetary('Piutang Belum Lunas', readonly=True, currency_field='company_currency_id', groups=APPROVER, help='Saat pengajuan dibuat.')
    partner_overdue = fields.Monetary('Sudah Lewat Jatuh Tempo', readonly=True, currency_field='company_currency_id', groups=APPROVER, help='Saat pengajuan dibuat.')
    partner_credit_limit = fields.Monetary('Batas Kredit Pelanggan', readonly=True, currency_field='company_currency_id', groups=APPROVER, help='Saat pengajuan dibuat.')
    partner_credit_used = fields.Monetary('Terpakai dengan Penawaran Ini', readonly=True, currency_field='company_currency_id', groups=APPROVER,
                                          help='Piutang, pesanan yang belum ditagih, dan bagian penawaran ini yang tidak dibayar di muka, saat pengajuan dibuat.')
    partner_credit_added = fields.Monetary('Tambahan Piutang', readonly=True, currency_field='company_currency_id', groups=APPROVER, help='Bagian penawaran ini yang tidak dibayar di muka, saat pengajuan dibuat.')
    reason_note = fields.Text('Alasan Pemohon', readonly=True)
    state = fields.Selection(STATES, 'Status', default='pending', required=True, readonly=True, index=True, tracking=True)
    decision_note = fields.Text('Catatan Keputusan')
    decided_by = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True)
    decided_at = fields.Datetime('Diputuskan Pada', readonly=True)
    can_decide = fields.Boolean(compute='_compute_can_decide')

    @api.depends('order_id', 'partner_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.order_name or "-"} · {rec.partner_id.sudo().name or "-"}'

    @api.depends_context('uid')
    @api.depends('state', 'approval_request_id.approver_ids.status')
    def _compute_can_decide(self):
        for rec in self:
            waiting = rec.sudo().approval_request_id.approver_ids.filtered(lambda a: a.status == 'pending').user_id
            rec.can_decide = rec.state == 'pending' and self.env.user in waiting

    # ------------------------------------------------------------------ CRUD: hanya sistem
    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Pengajuan dibuat dari tombol “Ajukan Persetujuan” di penawaran.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if set(vals) - APPROVER_WRITABLE:
                raise AccessError(self.env._('Isi pengajuan tidak dapat diubah. Ajukan lagi dari penawaran.'))
            if 'decision_note' in vals and self.filtered(lambda r: not r.can_decide):
                raise AccessError(self.env._('Catatan keputusan hanya dapat diisi oleh penyetuju yang sedang ditunggu.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(self.env._('Riwayat pengajuan tidak dapat dihapus.'))

    # ------------------------------------------------------------------ mengajukan
    @api.model
    def _request(self, order, reason, term=None):
        """`term`: termin baru yang diminta, hanya untuk pesanan yang sudah dikonfirmasi."""
        order.ensure_one()
        order.check_access('write')
        self.env.cr.execute('SELECT id FROM sale_order WHERE id = %s FOR UPDATE', [order.id])
        blocker = order._exception_blocker()
        if blocker:
            raise UserError(blocker)
        confirmed = order.state == 'sale'
        if confirmed and not term:
            raise UserError(self.env._('Pilih termin yang diminta pelanggan.'))
        issues = {**order._control_issues(term=term), 'moq': [], 'overdue': None, 'credit': False} if confirmed else order._control_issues()
        if confirmed and not order._riskier_terms(order._control_terms(), term):
            raise UserError(self.env._('Termin ini tidak perlu persetujuan. Ubah langsung di pesanan.'))
        if not confirmed and not issues['open']:
            raise UserError(self.env._('Penawaran ini sudah memenuhi syarat, jadi tidak perlu persetujuan.'))
        reason = (reason or '').strip()
        if not reason:
            raise UserError(self.env._('Tulis alasannya supaya penyetuju dapat memutuskan.'))
        terms = issues['terms'] or {}
        standard = terms.get('standard') or {}
        due, overdue = self._receivable(order)
        limit, used = self.env['clickerp.sale.control']._credit_position(order)
        request = internal(self.sudo()).create({
            'order_id': order.id, 'company_id': order.company_id.id, 'currency_id': order.currency_id.id, 'partner_id': order.partner_id.id,
            'submitter_id': self.env.uid, 'amount_total': order.amount_total, 'summary': '\n'.join(order._control_texts(issues)), 'reason_note': reason,
            'terms_needed': bool(terms.get('texts')), 'overdue_needed': issues['overdue'] is not None, 'credit_needed': issues['credit'],
            'partner_credit_limit': limit, 'partner_credit_used': used, 'partner_credit_added': self.env['clickerp.sale.control']._credit_added(order), 'standard_term': standard['term'].name if standard else False, 'standard_days': standard.get('days', 0),
            'standard_dp': standard.get('dp', 0.0), 'term_name': (term if confirmed else order.payment_term_id).name or self.env._('Tunai'), 'term_days': terms.get('days', 0),
            'after_confirm': confirmed, 'new_term_id': term.id if confirmed else False, 'dp_percent': terms.get('dp', 0.0), 'partner_due': due, 'partner_overdue': overdue, 'line_ids': [(0, 0, {
                'product_id': product.id, 'minimum': minimum, 'qty': qty}) for product, minimum, qty in issues['moq']]})
        request.with_env(self.env)._submit_approval()
        order.message_post(body=self.env._('Persetujuan diajukan: %s', '; '.join(order._control_texts(issues))))
        return request.with_env(self.env)

    @api.model
    def _receivable(self, order):
        """Piutang pelanggan dalam mata uang perusahaan: (belum lunas, lewat jatuh tempo)."""
        domain = [('commercial_partner_id', '=', order.partner_id.commercial_partner_id.id), ('company_id', '=', order.company_id.id), ('state', '=', 'posted'),
                  ('move_type', 'in', ('out_invoice', 'out_refund')), ('payment_state', 'in', ('not_paid', 'partial'))]
        Move = self.env['account.move'].sudo()
        total = lambda extra: Move._read_group(domain + extra, [], ['amount_residual_signed:sum'])[0][0] or 0.0
        return total([]), total([('invoice_date_due', '<', fields.Date.context_today(self))])

    # ------------------------------------------------------------------ masih berlaku untuk penawarannya?
    def _covers_terms(self, order, days, dp):
        self.ensure_one()
        return self.terms_needed and self._same_deal(order) and days <= self.term_days and float_compare(dp, self.dp_percent, precision_digits=4) >= 0

    def _covers_overdue(self, order):
        self.ensure_one()
        return self.overdue_needed and self._same_deal(order)

    def _covers_credit(self, order):
        self.ensure_one()
        added = self.env['clickerp.sale.control']._credit_added(order)
        return self.credit_needed and self._same_deal(order) and self.company_id.currency_id.compare_amounts(added, self.sudo().partner_credit_added) <= 0

    def _covers_moq(self, order, product, qty):
        self.ensure_one()
        row = self.line_ids.filtered(lambda l: l.product_id == product)
        return self._same_deal(order) and bool(row) and product.uom_id.compare(qty, row[0].qty) >= 0

    def _same_deal(self, order):
        return (order.partner_id._origin == self.partner_id and order.currency_id == self.currency_id
                and self.currency_id.compare_amounts(order.amount_total, self.amount_total) <= 0)

    def _outdated(self):
        """Isi penawaran sekarang lebih berisiko daripada yang diajukan, atau (selama menunggu) tidak lagi sama kebutuhannya."""
        self.ensure_one()
        order = self.order_id
        if self.after_confirm:
            return order.state != 'sale' or order.locked or not self._same_deal(order) or not order._riskier_terms(order._control_terms(), self.new_term_id)
        if order.state == 'cancel' or not self._same_deal(order):
            return True
        needed = order._control_issues(approvals=self.browse())
        if self.terms_needed and needed['terms'] and needed['terms']['texts'] and not self._covers_terms(order, needed['terms']['days'], needed['terms']['dp']):
            return True
        if any(product in self.line_ids.product_id and not self._covers_moq(order, product, qty) for product, _minimum, qty in needed['moq']):
            return True
        if needed['credit'] and self.credit_needed and not self._covers_credit(order):
            return True
        if self.state != 'pending':
            return False
        approved = order.sudo().exception_ids.filtered(lambda e: e.state == 'approved')
        return not order._control_issues(approvals=approved)['open'] or order._control_issues(approvals=approved | self)['open']

    def _invalidate(self, note=None):
        self.ensure_one()
        internal(self).write({'state': 'invalidated'})
        request = self.sudo().approval_request_id
        if request.state == 'pending':
            request.approver_ids.write({'status': 'cancel'})
            request._clear_activities()
            request.state = 'cancel'
        self.env['pi.decision']._log('commercial_exception', self, 'invalidated', self.env._('Syarat khusus %s tidak berlaku lagi', self.display_name),
                                     approval=request)
        self.order_id.message_post(body=note or self.env._('Persetujuan syarat khusus gugur karena pelanggan, nilai, atau syaratnya berubah. Ajukan lagi bila masih diperlukan.'),
                                   partner_ids=self.submitter_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    # ------------------------------------------------------------------ kait persetujuan
    def _approval_group(self):
        return APPROVER

    def _approval_category(self):
        return 'clickerp_sale_control.category_exception'

    def _approval_amount(self):
        return self.amount_total

    def _approval_pending_state(self):
        return 'pending'

    def _approval_missing_approver_message(self):
        return self.env._('Belum ada penyetuju selain Anda. Minta Administrator menunjuknya di Penjualan ▸ Konfigurasi ▸ Kendali Penjualan.')

    def _on_approved(self, request, actor):
        if self._outdated():
            raise UserError(self.env._('Isi penawaran sudah berubah sejak diajukan. Minta pemohon mengajukan ulang.'))
        self._decide('approved', request, actor)
        order = self.order_id.sudo()
        text = self.env._('Syarat khusus disetujui oleh %(u)s. %(next)s', u=actor.name,
                          next=self.env._('Diskonnya masih menunggu keputusan.') if order.discount_pending else order._quote_ready_text())
        if self.after_confirm:
            text = self.env._('Termin baru disetujui oleh %(u)s: %(a)s → %(b)s. Pesanan langsung memakainya. Faktur yang sudah dibuat tidak berubah.', u=actor.name,
                              a=self.order_id.payment_term_id.name or self.env._('Tunai'), b=self.new_term_id.name)
            self.order_id.sudo().write({'payment_term_id': self.new_term_id.id})
        self.order_id.message_post(body=text,
                                   partner_ids=self.submitter_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    def _on_refused(self, request, actor):
        if not (self.decision_note or '').strip():
            raise UserError(self.env._('Tulis alasan penolakan di “Catatan Keputusan”, lalu klik “Tolak”.'))
        self._decide('rejected', request, actor)
        self.order_id.message_post(body=self.env._('Syarat khusus ditolak oleh %(u)s: %(n)s', u=actor.name, n=self.decision_note),
                                   partner_ids=self.submitter_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    def _on_cancelled(self, request):
        internal(self).write({'state': 'cancelled'})
        self.order_id.message_post(body=self.env._('Pengajuan syarat khusus ditarik.'))

    def _decide(self, state, request, actor):
        internal(self).write({'state': state, 'decided_by': actor.id, 'decided_at': self.env.cr.now()})
        label = self.env._('disetujui') if state == 'approved' else self.env._('ditolak')
        self.env['pi.decision']._log('commercial_exception', self, state, self.env._('Syarat khusus %(n)s %(s)s', n=self.display_name, s=label),
                                     reason=self.decision_note, approval=request, user=actor, evidence={
                                         'term_days': self.term_days, 'dp': self.dp_percent, 'standard_days': self.standard_days, 'standard_dp': self.standard_dp,
                                         'amount_total': self.amount_total, 'overdue': self.overdue_needed and self.partner_overdue,
                                         'credit': self.credit_needed, 'moq': [{'product': l.product_id.id, 'minimum': l.minimum, 'qty': l.qty} for l in self.line_ids]})

    # ------------------------------------------------------------------ tombol
    def decide(self, decision, note=None):
        """decision: approve | reject."""
        self.ensure_one()
        self.check_access('read')
        if decision not in ('approve', 'reject'):
            raise UserError(self.env._('Keputusan tidak dikenal.'))
        if self.state != 'pending':
            raise UserError(self.env._('Pengajuan ini sudah diputuskan atau tidak berlaku lagi.'))
        if self.sudo().submitter_id == self.env.user:
            raise UserError(self.env._('Anda yang mengajukannya, jadi keputusannya harus diambil orang lain.'))
        if not self.can_decide:
            raise AccessError(self.env._('Anda bukan penyetuju yang ditunggu pada pengajuan ini.'))
        internal(self.sudo()).write({'decision_note': (note if note is not None else self.decision_note or '').strip() or False})
        request = self.approval_request_id
        return request.action_approve() if decision == 'approve' else request.action_refuse()

    def action_approve(self):
        return self.decide('approve')

    def action_reject(self):
        return self.decide('reject')

    def action_cancel_request(self):
        self.ensure_one()
        return self.approval_request_id.action_cancel()

    def action_open_order(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.order_id.id, 'view_mode': 'form'}


class SaleExceptionLine(models.Model):
    _name = 'clickerp.sale.exception.line'
    _description = 'Produk di Bawah Minimum'

    exception_id = fields.Many2one('clickerp.sale.exception', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='exception_id.company_id', store=True)
    product_id = fields.Many2one('product.product', 'Produk', required=True, readonly=True, ondelete='restrict')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Satuan')
    minimum = fields.Float('Minimum', readonly=True, digits='Product Unit')
    qty = fields.Float('Diminta', readonly=True, digits='Product Unit')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Pengajuan dibuat dari tombol “Ajukan Persetujuan” di penawaran.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('Isi pengajuan tidak dapat diubah. Ajukan lagi dari penawaran.'))

    def unlink(self):
        raise AccessError(self.env._('Riwayat pengajuan tidak dapat dihapus.'))


class SaleExceptionWizard(models.TransientModel):
    _name = 'clickerp.sale.exception.wizard'
    _description = 'Ajukan Persetujuan'

    order_id = fields.Many2one('sale.order', 'Penawaran', required=True, readonly=True, ondelete='cascade')
    after_confirm = fields.Boolean(compute='_compute_after_confirm')
    payment_term_id = fields.Many2one('account.payment.term', 'Termin yang Diminta')
    summary = fields.Text('Yang Diminta', compute='_compute_summary')
    reason_note = fields.Text('Alasan')

    @api.depends('order_id')
    def _compute_after_confirm(self):
        for rec in self:
            rec.after_confirm = rec.order_id.state == 'sale'

    @api.depends('order_id', 'payment_term_id')
    def _compute_summary(self):
        for rec in self:
            order = rec.order_id
            if not rec.after_confirm:
                rec.summary = '\n'.join(order._control_texts(order._control_issues()))
            elif rec.payment_term_id:
                rec.summary = '\n'.join(order._riskier_terms(order._control_terms(), rec.payment_term_id)) \
                    or self.env._('Termin ini tidak perlu persetujuan. Ubah langsung di pesanan.')
            else:
                rec.summary = False

    def action_submit(self):
        self.ensure_one()
        self.env['clickerp.sale.exception']._request(self.order_id, self.reason_note, self.payment_term_id)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'info', 'title': self.env._('Persetujuan diajukan'), 'message': self.env._('Menunggu keputusan penyetuju. Anda akan diberi tahu.'),
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}
