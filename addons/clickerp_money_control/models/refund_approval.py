"""Pengajuan pengembalian di mesin Persetujuan: siapa yang memutuskan, siapa yang tidak boleh, dan apa yang terjadi sesudahnya."""
from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import LockError, UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.navigation import guide_error

from .refund_type import SOURCES

REFUND = 'clickerp.refund.request'
TODO = 'mail.mail_activity_data_todo'


class RefundRequest(models.Model):
    _name = 'clickerp.refund.request'
    _inherit = ['clickerp.refund.request', 'clickerp.approval.mixin']

    approved_at = fields.Datetime('Disetujui Pada', readonly=True)
    reminded_at = fields.Datetime(readonly=True)
    short_told = fields.Boolean(readonly=True)
    warning_text = fields.Text('Perhatikan', compute='_compute_warning_text', compute_sudo=True, help='Untuk dipertimbangkan. Tidak memotong nominalnya dengan sendirinya.')

    # ------------------------------------------------------------------ matriks
    def _rules(self):
        """(aturan yang berlaku, aturan tambahan). Tanpa aturan yang cocok berarti tidak bisa dibayar."""
        self.ensure_one()
        request = self.sudo()
        amount = request.currency_id._convert(request.approved_amount, request.company_id.currency_id, request.company_id, fields.Date.context_today(self))
        rules = self.env['clickerp.refund.rule'].sudo().search([('company_id', 'in', (False, request.company_id.id))]).filtered(lambda rule: rule._matches(request, amount))
        return rules.filtered(lambda rule: not rule.extra)[:1], rules.filtered('extra')

    def _approval_gate(self):
        """Gerbang yang disusun dari matriks, bukan dari Konfigurasi Gerbang: penyetujunya bergantung pada nominal, risiko, dan jenisnya."""
        rule = self._rules()[0]
        Gate = self.env['clickerp.approval.gate'].sudo()
        return Gate.new({'category_id': rule.category_id.id, 'amount_field': 'approved_amount', 'min_amount': 0.0}) if rule else Gate

    def _approval_applicable(self):
        return self.state in ('review', 'approval', 'approved')

    def _approval_content(self):
        content, request = super()._approval_content(), self.sudo()
        return {**content, 'account': request.dest_print, 'holder': request.dest_holder or '', 'source': request.payout_move_id.id, 'risk': request.risk}

    def _approval_diff(self, old, new):
        """Setiap perubahan menggugurkan persetujuan, juga nominal yang turun."""
        labels = {'totals': self.env._('nominal atau mata uangnya'), 'partner': self.env._('pelanggannya'), 'account': self.env._('rekening tujuannya'), 'holder': self.env._('pemilik rekeningnya'),
                  'source': self.env._('dokumen uangnya'), 'risk': self.env._('risikonya')}
        return [label for name, label in labels.items() if old.get(name) != new[name]]

    # ------------------------------------------------------------------ disetujui dengan perubahan
    def _approval_adjust_items(self, content):
        """Hanya nominalnya. Rekening tujuan, pemiliknya, dan dokumen uangnya tidak bisa diubah dari persetujuan."""
        return [{'kind': 'amount', 'name': self.env._('Dikembalikan'), 'currency_id': self.currency_id.id, 'asked_amount': self.approved_amount, 'ok_amount': self.approved_amount}]

    def _approval_adjust_apply(self, approval):
        request, item = self.sudo(), approval.item_ids[:1]
        if request.state != 'approval' or request.currency_id.compare_amounts(request.approved_amount, item.asked_amount):
            raise UserError(self.env._('Pengajuan %s sudah berubah sejak diajukan. Tolak permintaan ini, lalu minta diajukan ulang.', request.name))
        if request.currency_id.compare_amounts(item.ok_amount, 0) <= 0:
            raise UserError(self.env._('Nominalnya harus lebih dari nol. Untuk tidak mengembalikannya, klik “Tolak”.'))
        request.write({'approved_amount': item.ok_amount})
        request._reserve()      # yang dipesan mengikuti nominal barunya; sisanya lepas dan tetap milik pelanggan
        request._event('amount_changed', f'{request._money(item.asked_amount)} → {request._money(item.ok_amount)}', before=item.asked_amount, after=item.ok_amount, approval=approval.id)

    # ------------------------------------------------------------------ siapa yang tidak boleh memutuskan
    def _barred(self):
        """Orang yang ikut menyiapkan pengajuan ini. Berlaku untuk siapa pun, termasuk Administrator."""
        self.ensure_one()
        request = self.sudo()
        return request.staff_id | (self.env['res.users'] if request.company_id.money_checker_may_approve else request._account_checkers())

    def _account_checkers(self):
        return self.sudo().evidence_ids.filtered(lambda e: e.kind == 'account' and e.state == 'accepted').checked_by_id

    # ------------------------------------------------------------------ meminta persetujuan
    def action_request_approval(self):
        self._need_finance('review')
        _, request = self.env._, self.sudo()
        if self.env.user in request._account_checkers():
            raise UserError(_('Anda yang memeriksa rekening tujuannya, jadi persetujuannya diminta rekan lain.'))
        if self._wrong_destination():
            raise UserError(_('Salah transfer hanya dikembalikan ke rekening yang mengirimnya. Rekening tujuan pengajuan ini berbeda dari rekening pengirim menurut bank.'))
        base, extra = self._rules()
        if not base:
            raise guide_error(self.env, _('Belum ada aturan persetujuan untuk nominal, jenis, atau risiko ini, jadi uangnya belum bisa dikembalikan. Lengkapi di Aturan Persetujuan.'),
                              'clickerp_money_control.action_refund_rule', _('Buka Aturan Persetujuan'), record=self[:1])
        empty = (base | extra).filtered(lambda rule: not rule.category_id.approver_ids and not rule.category_id.manager_approval)
        if empty:
            raise guide_error(self.env, _('Penyetuju untuk aturan “%s” belum diisi. Isi di Aturan Persetujuan.', empty[0].name),
                              'clickerp_money_control.action_refund_rule', _('Buka Aturan Persetujuan'), record=self[:1])
        people = self.env['res.users'].sudo().browse([row['user_id'] for row in self._approver_rows(self.env.user, self.env.user | self._barred())])
        same = people & (self.env.user | self._barred())
        if same:
            raise guide_error(self.env, _('%s penyetujunya, tetapi ikut menyiapkan pengajuan ini dan tidak punya atasan yang bisa menggantikan. Minta rekan lain yang mengajukannya, atau tambah penyetuju di Uang Masuk & Pengembalian ▸ Aturan Persetujuan.',
                              ', '.join(same.mapped('name'))),
                              'clickerp_money_control.action_refund_rule', _('Buka Aturan Persetujuan'), record=self[:1])
        self._reserve()
        request.write({'state': 'approval', 'reminded_at': False, 'short_told': False, 'user_id': request.user_id.id or self.env.uid})
        request.activity_unlink([TODO])
        super().action_request_approval()
        approval = request._approval_requests()[:1]
        approval.write({'reason': request._decision_table(), 'partner_id': request.partner_id.id})
        self._event('approval_requested', f'{request._money(request.approved_amount)} · {", ".join((base | extra).mapped("name"))}', amount=request.approved_amount, currency=request.currency_id.name,
                    available=request.available_amount, approvers=approval.approver_ids.user_id.mapped('login'), risk=request.risk)
        return True

    def _approver_rows(self, owner, applicants):
        """Penyetuju dari aturan yang berlaku, ditambah semua penyetuju aturan tambahan sebagai wajib."""
        self.ensure_one()
        base, extra = self._rules()
        rows = {row['user_id']: row for row in base.category_id._approvers_for(owner, applicants, self.company_id)}
        for index, rule in enumerate(extra):
            for row in rule.category_id._approvers_for(owner, applicants, self.company_id):
                rows.setdefault(row['user_id'], {**row, 'sequence': 1000 * (index + 1) + row['sequence']})['required'] = True
        return list(rows.values())

    def _money(self, amount):
        return formatLang(self.env, amount, currency_obj=self.currency_id)

    def _decision_table(self):
        """Semua yang perlu dilihat penyetuju, di permintaannya sendiri: ia belum tentu punya hak membuka pengajuannya."""
        self.ensure_one()
        _, request = self.env._, self.sudo()
        checkers = request._account_checkers()
        source = request.payout_move_id
        received = self.env['clickerp.refund.contact']._bank_lines(source)
        prepared = [*(self.env.user | request.staff_id).mapped('name'), request.manual_by_id and f'{request.manual_by_id.name} ({request.manual_note})']
        rows = [
            (_('Pelanggan'), request.partner_id.display_name), (_('Jenis'), request.type_id.name), (_('Diminta pelanggan'), request._money(request.requested_amount)),
            (_('Akan dikembalikan'), request._money(request.approved_amount)),
            (_('Uangnya'), ' · '.join([dict(SOURCES)[request.source_kind], source.name or '-', source.date.strftime('%d/%m/%Y')])),
            (_('Diterima di bank'), '\n'.join(filter(None, (' · '.join(filter(None, [line.date.strftime('%d/%m/%Y'), formatLang(self.env, line._clickerp_amount(), currency_obj=line._clickerp_currency()), line.partner_name or ''])) for line in received)))),
            (_('Sisa yang bisa dikembalikan'), request._money(self._limit(source, request.partner_id, request))),
            (_('Ke rekening'), f'{request.dest_bank or ""} •••• {request.dest_last4} · {request.dest_holder or "-"}'.strip()),
            (_('Rekeningnya'), _('Rekening asal menurut bank') if request.dest_origin else _('Rekening lain: %s', request.dest_reason or '-')),
            (_('Diperiksa oleh'), ', '.join(checkers.mapped('name')) or _('Tidak perlu bukti rekening')),
            (_('Risiko'), '\n'.join(filter(None, [dict(request._fields['risk'].selection)[request.risk], request.risk_note]))),
            (_('Perhatikan'), request.warning_text), (_('Alasan pelanggan'), request.reason), (_('Disiapkan oleh'), ', '.join(filter(None, prepared)))]
        body = Markup().join(Markup('<tr><th class="pe-3 align-top text-nowrap">%s</th><td style="white-space: pre-line">%s</td></tr>') % row for row in rows if row[1])
        return Markup('<table class="table table-sm mb-0"><tbody>%s</tbody></table>') % body

    @api.depends('partner_id', 'company_id')
    def _compute_warning_text(self):
        today = fields.Date.context_today(self)
        for request in self:
            due = sum(amount for (amount,) in self.env['account.move.line']._read_group([
                ('partner_id', 'child_of', request.partner_id.ids), ('company_id', '=', request.company_id.id), ('parent_state', '=', 'posted'), ('account_id.account_type', '=', 'asset_receivable'),
                ('amount_residual', '>', 0), ('date_maturity', '<', today)], [], ['amount_residual:sum'])) if request.partner_id else 0
            request.warning_text = self.env._('Pelanggan ini masih punya tagihan lewat tempo %s. Tawarkan dulu dipakai untuk tagihan itu.',
                                              formatLang(self.env, due, currency_obj=request.company_id.currency_id)) if due else False

    # ------------------------------------------------------------------ setelah diputuskan
    def _clickerp_on_approval(self, approval, state):
        request, _ = self.sudo(), self.env._
        if approval != request._approval_requests()[:1]:
            return
        if state == 'refused':
            names = ', '.join(approval.approver_ids.filtered(lambda line: line.status == 'refused').user_id.mapped('name'))
            request._back_to_review('approval_refused', _('%(who)s: %(why)s', who=names, why=approval.refuse_reason or '-'))
            return
        try:
            request.lock_for_update()
        except LockError as error:
            raise UserError(_('Pengajuan ini sedang diproses. Coba lagi sebentar.')) from error
        request.invalidate_recordset()
        if request.state != 'approval':
            raise UserError(_('Pengajuan %s tidak sedang menunggu persetujuan. Tolak permintaan ini, lalu minta diajukan ulang.', request.name))
        super()._clickerp_on_approval(approval, state)
        if not request._covered():
            raise UserError(_('Uangnya sudah terpakai sebagian sejak diajukan, jadi %s belum bisa disetujui. Tolak permintaan ini supaya Keuangan memeriksanya.', request.name))
        request.write({'state': 'approved', 'approved_at': fields.Datetime.now()})
        people = ', '.join(approval.approver_ids.filtered(lambda line: line.status == 'approved').user_id.mapped('name'))
        request._event('approval_granted', f'{request._money(request.approved_amount)} · {people}', amount=request.approved_amount, currency=request.currency_id.name, approval=approval.id,
                       document=request.payout_move_id.name, account=f'•••• {request.dest_last4}')
        request._tell_staff(_('%s disetujui, siapkan pembayarannya', request.name))
        request._tell_customer(_('Pengajuan Anda disetujui sebesar %(amount)s. Kami sedang menyiapkan pengirimannya ke rekening berakhiran %(last)s.', amount=request._money(request.approved_amount), last=request.dest_last4))

    def _back_to_review(self, action, note):
        """Persetujuannya gugur, uangnya dilepas, dan pengajuannya kembali ke Keuangan."""
        self.ensure_one()
        request = self.sudo()
        if request.state not in ('approval', 'approved'):
            return
        request._drop_approval(note)
        request.write({'state': 'review', 'approved_at': False, 'internal_note': '\n'.join(filter(None, [request.internal_note, note]))})
        request._event(action, note)
        request._tell_staff(self.env._('%s kembali ditinjau', request.name))

    def _drop_approval(self, note):
        for request in self.sudo():
            request._release()
            request._approval_requests().filtered(lambda a: a.state in ('new', 'pending', 'approved'))._supersede(note)

    def action_withdraw_approval(self):
        self._need_finance('approval', 'approved')
        self._back_to_review('approval_withdrawn', self.env._('Ditarik kembali oleh %s', self.env.user.name))
        return True

    def _close(self, state, action, summary):
        self._drop_approval(summary)
        return super()._close(state, action, summary)

    # ------------------------------------------------------------------ dijaga setiap hari
    @api.model
    def _cron_watch(self):
        """Penyetuju yang terlalu lama diingatkan, lalu diteruskan ke atasannya. Uang yang terpakai setelah dipesan dikabarkan ke penanggung jawabnya."""
        now, _ = fields.Datetime.now(), self.env._
        for request in self.sudo().search([('state', 'in', ('approval', 'approved'))]):
            if not request._covered() and not request.short_told:
                request._tell_staff(_('Uang untuk %s kurang: sebagian sudah terpakai', request.name))
                request.short_told = True
            days = request.company_id.money_approval_days
            approval = request._approval_requests()[:1]
            if request.state != 'approval' or not days or approval.state != 'pending':
                continue
            for line in approval.approver_ids.filtered(lambda l: l.status == 'pending' and l.asked_at and l.asked_at < now - timedelta(days=days)):
                if line.asked_at < now - timedelta(days=2 * days):
                    late, above = line.user_id, self.env['clickerp.approval.category']._superiors(line.user_id, approval.company_id)
                    if line._hand_over(above, _('%(who)s belum memutuskan selama %(days)s hari, jadi diteruskan ke atasannya.', who=late.name, days=2 * days)):
                        line.asked_at = now
                        request._event('approval_escalated', f'{late.name} → {line.user_id.name}')
                        continue
                if not request.reminded_at or request.reminded_at < line.asked_at:
                    approval.message_notify(partner_ids=line.user_id.partner_id.ids, subject=_('Menunggu keputusan Anda: %s', approval.name),
                                            body=_('Pengembalian dana ini sudah menunggu lebih dari %s hari.', days))
                    request.reminded_at = now


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def _refund(self):
        self.ensure_one()
        return self._linked_record() if self.res_model == REFUND else None

    def _category_approvers(self):
        refund = self._refund()
        return refund._approver_rows(self.request_owner_id, self._applicants()) if refund else super()._category_approvers()

    def _applicants(self):
        refund = self._refund()
        return super()._applicants() | (refund._barred() if refund else self.env['res.users'])

    def _check_approvers(self):
        """Penyetuju tambahan tidak ikut mengisi jumlah minimum penyetuju biasa: semuanya tetap harus memutuskan."""
        result = super()._check_approvers()
        for rec in self.sudo().filtered(lambda r: r.res_model == REFUND):
            base = rec.category_id._approvers_for(rec.request_owner_id, rec._applicants(), rec.company_id)
            extra = rec.approver_ids.user_id - self.env['res.users'].browse([row['user_id'] for row in base])
            rec.approval_minimum = max(rec.category_id.approval_minimum, 1) + len(extra)
        return result

    def _check_refund_decider(self):
        for rec in self.sudo().filtered(lambda r: r.res_model == REFUND):
            if self.env.user in rec._applicants():
                raise UserError(self.env._('Anda ikut menyiapkan pengembalian dana ini, jadi tidak bisa menyetujuinya. Aturan ini berlaku untuk semua orang, termasuk administrator.'))

    def action_approve(self):
        self._check_refund_decider()
        return super().action_approve()

    def action_force_approve(self):
        if self.sudo().filtered(lambda r: r.res_model == REFUND):
            raise UserError(self.env._('Pengembalian dana tidak bisa disetujui paksa. Setiap penyetujunya memutuskan sendiri.'))
        return super().action_force_approve()

    def action_withdraw(self):
        if self.sudo().filtered(lambda r: r.res_model == REFUND and r.state == 'refused'):
            raise UserError(self.env._('Penolakannya sudah kembali ke Keuangan. Minta mereka mengajukannya lagi.'))
        return super().action_withdraw()

    def action_draft(self):
        if self.sudo().filtered(lambda r: r.res_model == REFUND):
            raise UserError(self.env._('Ajukan lagi dari pengajuan pengembaliannya, supaya uang dan rekeningnya diperiksa ulang.'))
        return super().action_draft()

    def action_cancel(self):
        result = super().action_cancel()
        for rec in self:
            refund = rec.sudo()._refund()
            if refund and rec.sudo() == refund._approval_requests()[:1]:
                refund._back_to_review('approval_withdrawn', self.env._('Permintaan persetujuannya dibatalkan %s', self.env.user.name))
        return result
