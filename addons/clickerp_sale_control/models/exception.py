"""Pengajuan syarat khusus: termin, DP, dan MOQ suatu penawaran, diputuskan sekali lewat Persetujuan ClickERP.

Penyetuju boleh mengubah termin, DP, minimum pesanan, dan nilai pesanan yang ia setujui. Yang diminta dan yang disetujui sama-sama tersimpan.
Termin dan DP yang diubah langsung masuk ke penawarannya, dan penahannya terbuka selama pelanggan, nilai, dan syaratnya tidak lebih berisiko dari yang disetujui.
Untuk pesanan yang sudah dikonfirmasi, yang diajukan adalah termin baru, dan termin itu langsung dipakai pesanan begitu disetujui."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_compare
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .control import APPROVER

STATES = [('pending', 'Menunggu Keputusan'), ('approved', 'Disetujui'), ('rejected', 'Ditolak'), ('cancelled', 'Dibatalkan'),
          ('invalidated', 'Tidak Berlaku Lagi')]
DECIDER = {'ok_term_id', 'ok_dp_percent', 'ok_amount', 'line_ids'}      # yang boleh diubah penyetuju; barisnya memeriksa sendiri
APPROVER_WRITABLE = {'decision_note', 'pair_decision_note', 'message_follower_ids', 'activity_ids', 'message_ids', 'message_main_attachment_id'}


def _number(value):
    return f'{value:.4f}'.rstrip('0').rstrip('.')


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
    ok_term_id = fields.Many2one('account.payment.term', 'Termin Disetujui', ondelete='restrict', help='Diisi termin yang diminta. Penyetuju boleh menggantinya. Kosong berarti tunai.')
    ok_dp_percent = fields.Float('DP Disetujui', help='Uang muka paling kecil yang mengikat penawaran ini.')
    ok_amount = fields.Monetary('Berlaku Sampai Nilai', help='Persetujuan gugur bila total pesanannya naik di atas angka ini.')
    terms_set = fields.Boolean(readonly=True)     # termin atau DP-nya ditetapkan penyetuju
    changed = fields.Boolean('Disetujui dengan Perubahan', readonly=True, help='Syarat yang disetujui berbeda dari yang diminta.')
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
    self_approved = fields.Boolean('Disetujui Sendiri', readonly=True, help='Pemohon dan penyetujunya orang yang sama.')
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
            rec.can_decide = rec.state == 'pending' and self.env.user in waiting and not (
                rec.submitter_id == self.env.user and rec._approval_superior(self.env.user, rec.company_id))

    # ------------------------------------------------------------------ CRUD: hanya sistem
    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Pengajuan dibuat dari tombol “Ajukan Persetujuan” di penawaran.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if set(vals) - APPROVER_WRITABLE - DECIDER:
                raise AccessError(self.env._('Isi pengajuan tidak dapat diubah. Ajukan lagi dari penawaran.'))
            if DECIDER & set(vals) and self.filtered(lambda r: not r.can_decide):
                raise AccessError(self.env._('Syarat yang disetujui hanya dapat diubah oleh penyetuju yang sedang ditunggu.'))
            if 'decision_note' in vals and self.filtered(lambda r: not r.can_decide):
                raise AccessError(self.env._('Catatan keputusan hanya dapat diisi oleh penyetuju yang sedang ditunggu.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(self.env._('Riwayat pengajuan tidak dapat dihapus.'))

    # ------------------------------------------------------------------ mengajukan
    @api.model
    def _request(self, order, reason, term=None, self_approve=False):
        """`term`: termin baru yang diminta, hanya untuk pesanan yang sudah dikonfirmasi. `self_approve`: pemohon sekaligus memutuskan,
        hanya bila ia penyetuju tanpa atasan yang berhak memutuskan."""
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
        if confirmed and not order._riskier_terms((*order._control_terms(), order._control_guard()), term):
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
            'ok_term_id': (term if confirmed else order.payment_term_id).id, 'ok_dp_percent': terms.get('dp', 0.0), 'ok_amount': order.amount_total,
            'after_confirm': confirmed, 'new_term_id': term.id if confirmed else False, 'dp_percent': terms.get('dp', 0.0), 'partner_due': due, 'partner_overdue': overdue, 'line_ids': [(0, 0, {
                'product_id': product.id, 'minimum': minimum, 'qty': qty, 'ok_minimum': qty}) for product, minimum, qty in issues['moq']]})
        request.with_env(self.env)._submit_approval(only=self.env.user if self_approve else None)
        order.message_post(body=self.env._('Persetujuan diajukan: %s', '; '.join(order._control_texts(issues))))
        if self_approve:
            request.with_env(self.env).decide('approve')
        return request.with_env(self.env)

    @api.model
    def _deciders(self, company):
        """(pengguna ini boleh memutuskan pengajuannya sendiri, nama atasan yang memutuskannya)"""
        superior = self._approval_superior(self.env.user, company)
        return bool(not superior and self.env.user.has_group(APPROVER)), superior.name or False

    @api.model
    def _receivable(self, order):
        """Piutang pelanggan dalam mata uang perusahaan: (belum lunas, lewat jatuh tempo)."""
        domain = [('commercial_partner_id', '=', order.partner_id.commercial_partner_id.id), ('company_id', '=', order.company_id.id), ('state', '=', 'posted'),
                  ('move_type', 'in', ('out_invoice', 'out_refund')), ('payment_state', 'in', ('not_paid', 'partial'))]
        Move = self.env['account.move'].sudo()
        total = lambda extra: Move._read_group(domain + extra, [], ['amount_residual_signed:sum'])[0][0] or 0.0
        return total([]), total([('invoice_date_due', '<', fields.Date.context_today(self))])

    # ------------------------------------------------------------------ masih berlaku untuk penawarannya?
    def _agreed_terms(self):
        """(hari terlama, DP) yang mengikat. Selama menunggu keputusan, yang dibandingkan adalah permintaannya, bukan angka yang sedang diketik penyetuju."""
        self.ensure_one()
        if self.state == 'pending':
            return self.term_days, self.dp_percent
        Control = self.env['clickerp.sale.control']
        dp = max(self.ok_dp_percent, Control._term_upfront(self.ok_term_id))
        return (0 if float_compare(dp, 1.0, precision_digits=4) >= 0 else Control._term_days(self.ok_term_id)), dp

    def _asked_term(self):
        """Termin yang diminta: termin baru untuk pesanan terkonfirmasi, selain itu termin penawarannya."""
        return self.new_term_id if self.after_confirm else self.order_id.payment_term_id

    def _terms_changed(self):
        """Penyetuju menetapkan termin atau DP sendiri."""
        self.ensure_one()
        return self.ok_term_id != self._asked_term() or bool(float_compare(self.ok_dp_percent, self.dp_percent, precision_digits=4))

    def _within_terms(self, order):
        return self._allows_terms(*order._control_terms(), order._control_guard())

    def _allows_terms(self, days, dp, guard):
        """Tidak lebih lama, DP-nya tidak lebih kecil, dan bagian yang lunas sebelum barang berangkat tidak berkurang."""
        self.ensure_one()
        agreed, Control = self._agreed_terms(), self.env['clickerp.sale.control']
        term = self.ok_term_id if self.state != 'pending' else self._asked_term()
        return days <= agreed[0] and float_compare(dp, agreed[1], precision_digits=4) >= 0 and not Control._guard_weaker(guard, Control._term_guard(term, agreed[1]))

    def _covers_terms(self, order, days, dp, guard):
        self.ensure_one()
        return (self.terms_needed or self.terms_set) and self._same_deal(order) and self._allows_terms(days, dp, guard)

    def _agreed_text(self):
        self.ensure_one()
        return self.env._('termin %(term)s dengan DP %(dp)s', term=self.ok_term_id.name or self.env._('Tunai'), dp=_number(self._agreed_terms()[1] * 100) + '%')

    def _covers_overdue(self, order):
        self.ensure_one()
        return self.overdue_needed and self._same_deal(order)

    def _covers_credit(self, order):
        self.ensure_one()
        added = self.env['clickerp.sale.control']._credit_added(order)
        # Penyetuju yang menaikkan nilai pesanannya sekaligus menyetujui tambahan piutangnya, sebanding nilainya.
        scale = self.ok_amount / self.amount_total if self.state != 'pending' and self.amount_total and self.ok_amount > self.amount_total else 1.0
        return self.credit_needed and self._same_deal(order) and self.company_id.currency_id.compare_amounts(added, self.sudo().partner_credit_added * scale) <= 0

    def _covers_moq(self, order, product, qty):
        self.ensure_one()
        row = self.line_ids.filtered(lambda l: l.product_id == product)
        return self._same_deal(order) and bool(row) and product.uom_id.compare(qty, row[0].qty if self.state == 'pending' else row[0].ok_minimum) >= 0

    def _agreed_minimum(self, order, product):
        """Minimum yang sudah disetujui untuk barang ini, walau jumlah penawarannya belum mencapainya."""
        return [line.ok_minimum for rec in self if rec.state == 'approved' and rec._same_deal(order) for line in rec.line_ids if line.product_id == product]

    def _same_deal(self, order):
        return (order.partner_id._origin == self.partner_id and order.currency_id == self.currency_id
                and self.currency_id.compare_amounts(order.amount_total, self.amount_total if self.state == 'pending' else self.ok_amount) <= 0
                # Termin atau DP yang ditetapkan penyetuju adalah syarat dari seluruh persetujuannya.
                and (self.state == 'pending' or not self.terms_set or self._within_terms(order)))

    def _outdated(self):
        """Isi penawaran sekarang lebih berisiko daripada yang diajukan, atau (selama menunggu) tidak lagi sama kebutuhannya."""
        self.ensure_one()
        order = self.order_id
        if self.after_confirm:
            return order.state != 'sale' or order.locked or not self._same_deal(order) or not order._riskier_terms((*order._control_terms(), order._control_guard()), self.new_term_id)
        if order.state == 'cancel' or not self._same_deal(order):
            return True
        needed = order._control_issues(approvals=self.browse())
        if self.terms_needed and needed['terms'] and needed['terms']['texts'] and not self._covers_terms(order, needed['terms']['days'], needed['terms']['dp'], order._control_guard()):
            return True
        # Minimum yang dinaikkan penyetuju belum tentu sudah dipenuhi: penawarannya tetap tertahan, tetapi persetujuannya tidak gugur.
        raised = self.line_ids.filtered(lambda l: self.state != 'pending' and l.uom_id.compare(l.ok_minimum, l.qty) > 0).product_id
        if any(product in self.line_ids.product_id - raised and not self._covers_moq(order, product, qty) for product, _minimum, qty in needed['moq']):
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

    def _approval_allow_self(self):
        return True     # sama seperti diskon: atasannya lebih dulu, dan pimpinan tidak menunggu bawahannya

    def _approval_category(self):
        return 'clickerp_sale_control.category_exception'

    def _approval_amount(self):
        return self.amount_total

    def _approval_pending_state(self):
        return 'pending'

    def _approval_missing_approver_message(self):
        return self.env._('Belum ada penyetuju. Tunjuk orangnya di Penjualan ▸ Konfigurasi ▸ Kendali Penjualan.')

    def _on_approved(self, request, actor):
        if self._outdated():
            raise UserError(self.env._('Isi penawaran sudah berubah sejak diajukan. Minta pemohon mengajukan ulang.'))
        self._check_ok()
        order, old_term = self.order_id.sudo(), self.order_id.sudo().payment_term_id
        terms_set, details = self._terms_changed(), self._ok_texts()
        internal(self).write({'terms_set': terms_set, 'changed': bool(details), 'ok_amount': max(self.ok_amount, self._amount_with_minimum())})
        self._decide('approved', request, actor)
        self.env['clickerp.approval.change']._log(self, [(self.env._('Syarat'), '-', text, 'other') for text in details], actor, self.submitter_id, self.decision_note)
        if terms_set or self.after_confirm:
            order.write({'payment_term_id': self.ok_term_id.id, **({'prepayment_percent': self.ok_dp_percent} if terms_set else {})})
        note = ' ' + self.env._('Yang diubah penyetuju: %s.', '; '.join(details)) if details else ''
        if self.after_confirm:
            text = self.env._('Termin baru disetujui oleh %(u)s: %(a)s → %(b)s. Pesanan langsung memakainya. Faktur yang sudah dibuat tidak berubah.%(note)s', u=actor.name,
                              a=old_term.name or self.env._('Tunai'), b=self.ok_term_id.name or self.env._('Tunai'), note=note)
        else:
            text = self.env._('Syarat khusus disetujui oleh %(u)s.%(note)s %(next)s', u=actor.name, note=note,
                              next=self.env._('Diskonnya masih menunggu keputusan.') if order.discount_pending else order._quote_ready_text())
        self.order_id.message_post(body=text,
                                   partner_ids=self.submitter_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    def _check_ok(self):
        self.ensure_one()
        if not 0 <= self.ok_dp_percent <= 1:
            raise ValidationError(self.env._('DP harus antara 0% dan 100%.'))
        if self.currency_id.compare_amounts(self.ok_amount, self.amount_total) < 0:
            raise ValidationError(self.env._('“Berlaku Sampai Nilai” lebih kecil daripada total yang diajukan. Tolak pengajuannya bila nilainya terlalu besar.'))
        for line in self.line_ids:
            if line.uom_id.compare(line.ok_minimum, 0) <= 0 or line.uom_id.compare(line.ok_minimum, line.minimum) > 0:
                raise ValidationError(self.env._('Minimum “%(p)s” harus di atas 0 dan paling banyak %(m)s.', p=line.product_id.name, m=_number(line.minimum)))

    def _amount_with_minimum(self):
        """Total pesanan bila jumlahnya dinaikkan ke minimum yang ditetapkan penyetuju; kenaikan itu permintaannya sendiri."""
        self.ensure_one()
        extra = 0.0
        for row in self.line_ids.filtered(lambda l: l.qty and l.uom_id.compare(l.ok_minimum, l.qty) > 0):
            lines = self.order_id.sudo().order_line.filtered(lambda l: l.product_id == row.product_id)
            extra += sum(lines.mapped('price_total')) / row.qty * (row.ok_minimum - row.qty)
        return self.currency_id.round(self.amount_total + extra)

    def _ok_texts(self):
        """Yang berbeda antara permintaan dan yang disetujui."""
        self.ensure_one()
        percent, cash, texts = lambda value: _number(value * 100) + '%', self.env._('Tunai'), []
        if self.ok_term_id != self._asked_term():
            texts.append(self.env._('termin %(a)s → %(b)s', a=self.term_name or cash, b=self.ok_term_id.name or cash))
        if float_compare(self.ok_dp_percent, self.dp_percent, precision_digits=4):
            texts.append(self.env._('DP %(a)s → %(b)s', a=percent(self.dp_percent), b=percent(self.ok_dp_percent)))
        texts += [self.env._('%(p)s minimal %(q)s %(u)s, diminta %(a)s', p=line.product_id.name, q=_number(line.ok_minimum), u=line.uom_id.name, a=_number(line.qty))
                  for line in self.line_ids if line.uom_id.compare(line.ok_minimum, line.qty)]
        if self.currency_id.compare_amounts(self.ok_amount, self.amount_total):
            texts.append(self.env._('berlaku sampai nilai %s', formatLang(self.env, self.ok_amount, currency_obj=self.currency_id)))
        return texts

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
        own = state == 'approved' and actor == self.submitter_id
        internal(self).write({'state': state, 'decided_by': actor.id, 'decided_at': self.env.cr.now(), 'self_approved': own})
        label = self.env._('disetujui pemohonnya sendiri') if own else self.env._('ditolak') if state != 'approved' else self.env._('disetujui dengan perubahan') if self.changed else self.env._('disetujui')
        self.env['pi.decision']._log('commercial_exception', self, state, self.env._('Syarat khusus %(n)s %(s)s', n=self.display_name, s=label),
                                     reason=self.decision_note, approval=request, user=actor, evidence={
                                         'self_approved': own, 'term_days': self.term_days, 'dp': self.dp_percent, 'ok_term': self.ok_term_id.id, 'ok_dp': self.ok_dp_percent, 'ok_amount': self.ok_amount, 'standard_days': self.standard_days, 'standard_dp': self.standard_dp,
                                         'amount_total': self.amount_total, 'overdue': self.overdue_needed and self.partner_overdue,
                                         'credit': self.credit_needed, 'moq': [{'product': l.product_id.id, 'minimum': l.minimum, 'qty': l.qty, 'ok': l.ok_minimum} for l in self.line_ids]})

    # ------------------------------------------------------------------ tombol
    def decide(self, decision, note=None):
        """decision: approve | reject."""
        self.ensure_one()
        self.check_access('read')
        if decision not in ('approve', 'reject'):
            raise UserError(self.env._('Keputusan tidak dikenal.'))
        if self.state != 'pending':
            raise UserError(self.env._('Pengajuan ini sudah diputuskan atau tidak berlaku lagi.'))
        if self.sudo().submitter_id == self.env.user and not self.can_decide:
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
    ok_minimum = fields.Float('Minimum Disetujui', digits='Product Unit', help='Diisi jumlah yang diminta. Penyetuju boleh menaikkannya.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Pengajuan dibuat dari tombol “Ajukan Persetujuan” di penawaran.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if set(vals) - {'ok_minimum'}:
                raise AccessError(self.env._('Isi pengajuan tidak dapat diubah. Ajukan lagi dari penawaran.'))
            if self.exception_id.filtered(lambda e: not e.can_decide):
                raise AccessError(self.env._('Syarat yang disetujui hanya dapat diubah oleh penyetuju yang sedang ditunggu.'))
        return super().write(vals)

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
    can_self_approve = fields.Boolean(compute='_compute_deciders')
    superior_name = fields.Char('Diputuskan Atasan Anda', compute='_compute_deciders')

    @api.depends_context('uid')
    @api.depends('order_id')
    def _compute_deciders(self):
        for rec in self:
            rec.can_self_approve, rec.superior_name = self.env['clickerp.sale.exception']._deciders(rec.order_id.company_id)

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
                rec.summary = '\n'.join(order._riskier_terms((*order._control_terms(), order._control_guard()), rec.payment_term_id)) \
                    or self.env._('Termin ini tidak perlu persetujuan. Ubah langsung di pesanan.')
            else:
                rec.summary = False

    def action_submit_approve(self):
        """Penyetuju tanpa atasan mengajukan dan memutuskan sekaligus. Pengajuannya tetap tercatat lengkap."""
        return self._submit(self_approve=True)

    def action_submit(self):
        return self._submit()

    def _submit(self, self_approve=False):
        self.ensure_one()
        request = self.env['clickerp.sale.exception']._request(self.order_id, self.reason_note, self.payment_term_id, self_approve=self_approve)
        waiting = request.state == 'pending'
        done = self.env._('Pesanan langsung memakai termin baru.') if request.after_confirm else self.order_id._quote_ready_text()
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'info' if waiting else 'success', 'title': self.env._('Persetujuan diajukan') if waiting else self.env._('Syarat khusus disetujui'),
            'message': self.env._('Menunggu keputusan penyetuju. Anda akan diberi tahu.') if waiting else done,
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}
