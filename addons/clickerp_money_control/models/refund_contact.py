"""Alamat yang boleh menerima kode verifikasi. Terpisah dari email di kontak, karena email itu bisa diganti sendiri dari portal."""
import re
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import email_normalize

from odoo.addons.clickerp_guide.navigation import guide_error

from .crypt import box
from .refund_request import LIVE_STATES
from .statement_line import FINANCE

INVOICES = 30           # faktur terbayar terbaru yang ditawarkan
STATES = [('waiting', 'Menunggu Dibenarkan'), ('active', 'Berlaku'), ('revoked', 'Tidak Berlaku')]


class RefundContact(models.Model):
    _name = 'clickerp.refund.contact'
    _description = 'Kontak Portal'
    _order = 'state desc, id desc'
    _rec_name = 'partner_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, ondelete='restrict')
    partner_id = fields.Many2one('res.partner', 'Orang', required=True, readonly=True, ondelete='restrict', index=True)
    commercial_partner_id = fields.Many2one(related='partner_id.commercial_partner_id', string='Pelanggan', store=True)
    email = fields.Char('Email Penerima Kode', required=True, readonly=True)
    known_name = fields.Char('Nama Saat Diundang', readonly=True, help='Dibandingkan dengan nama pemilik rekening tujuan. Tidak ikut berubah bila nama kontaknya diganti.')
    state = fields.Selection(STATES, 'Status', required=True, readonly=True, default='waiting')
    active_from = fields.Datetime('Bisa Dibenarkan Sejak', readonly=True)
    added_by_id = fields.Many2one('res.users', 'Ditambahkan Oleh', readonly=True)
    confirmed_by_id = fields.Many2one('res.users', 'Dibenarkan Oleh', readonly=True)
    confirmed_at = fields.Datetime('Dibenarkan Pada', readonly=True)
    replaced = fields.Boolean('Mengganti Alamat Lama', readonly=True)
    sees_company = fields.Boolean('Kontak Keuangan', help='Melihat juga pengajuan rekannya di perusahaan yang sama.')

    _one_active = models.UniqueIndex("(company_id, partner_id) WHERE state = 'active'", 'Orang ini sudah punya alamat yang berlaku.')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Tambahkan lewat “Undang Pelanggan”.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and set(vals) - {'sees_company'}:
            raise UserError(self.env._('Alamat dan statusnya hanya berubah lewat tombolnya.'))
        result = super().write(vals)
        if 'sees_company' in vals:
            for contact in self:
                contact._event('contact_scope', self.env._('Kontak keuangan') if contact.sees_company else self.env._('Hanya pengajuannya sendiri'))
        return result

    def _event(self, action, summary, **details):
        self.ensure_one()
        return self.env['clickerp.money.event']._record(self, action, f'{self.partner_id.name}: {summary}', **details)

    def _masked(self):
        """d•••••@andalan.example: cukup untuk dikenali pemiliknya."""
        self.ensure_one()
        name, _sep, domain = self.email.partition('@')
        return f'{name[:1]}•••••@{domain}'

    def _need_finance(self):
        if not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._('Langkah ini dikerjakan Keuangan.'))
        self.check_access('read')

    # ------------------------------------------------------------------ siapa yang boleh masuk
    @api.model
    def _open(self, company):
        """Portal terbuka, dan kuncinya terpasang. Tanpa kunci tidak ada nomor rekening atau identitas yang bisa disimpan."""
        return company.sudo().money_portal_state != 'closed' and box.ready()

    @api.model
    def _for_user(self, user):
        """Kontak yang berlaku milik akun ini. Kosong berarti ia tidak bisa mengajukan apa pun."""
        contacts = self.sudo().search([('partner_id', '=', user.sudo().partner_id.id), ('state', '=', 'active')], order='id')
        return contacts.filtered(lambda contact: self._open(contact.company_id))

    # ------------------------------------------------------------------ yang ditawarkan di portal
    def _requests(self):
        """Pengajuan yang boleh dilihat: miliknya sendiri, dan milik rekannya bila ia kontak keuangan."""
        requests = self.env['clickerp.refund.request'].sudo()
        for contact in self:
            requests |= requests.search([('company_id', '=', contact.company_id.id), ('requester_id', '=', contact.partner_id.id)])
            if contact.sees_company:
                requests |= requests.search([('company_id', '=', contact.company_id.id), ('partner_id', '=', contact.commercial_partner_id.id), ('state', '!=', 'draft')])
        return requests.sorted('id', reverse=True)

    def _types(self, kind):
        return self.env['clickerp.refund.type'].sudo().search([('source', '=', kind), ('company_id', 'in', (False, self.company_id.id))])

    def _bank_journals(self):
        return self.env['account.journal'].sudo().search([('type', '=', 'bank'), ('company_id', '=', self.company_id.id)])

    def _sources(self):
        """Uang pelanggan ini yang bisa diajukan: kredit dan titipan yang terbukti dari bank, nota kredit, dan faktur yang sudah dibayar."""
        self.ensure_one()
        contact, Move, Request = self.sudo(), self.env['account.move'].sudo(), self.env['clickerp.refund.request'].sudo()
        partner, company = contact.commercial_partner_id, contact.company_id
        deposit = company.money_deposit_account_id
        credits = self.env['account.move.line'].sudo().search([
            ('partner_id', 'child_of', partner.id), ('company_id', '=', company.id), ('parent_state', '=', 'posted'), ('amount_residual', '<', 0),
            '|', ('account_id.account_type', '=', 'asset_receivable'), ('account_id', 'in', deposit.ids)])
        items = []
        for move in credits.move_id:
            note = move.move_type == 'out_refund'
            limit = min((ceiling for _doc, ceiling in Request._limits(move, partner)), default=0.0)
            if limit <= 0:
                continue        # jurnal manual, pembayaran yang belum ada di bank, atau nota kredit atas faktur yang belum dibayar
            kind = 'invoice' if note else 'deposit' if deposit in credits.filtered(lambda aml, move=move: aml.move_id == move).account_id else 'credit'
            title = self.env._('Nota kredit %s', move.name) if note else self.env._('Deposit') if kind == 'deposit' else self.env._('Uang yang belum dipakai')
            items.append({'move': move, 'kind': kind, 'amount': limit, 'title': title})
        for move in Move.search([('commercial_partner_id', '=', partner.id), ('company_id', '=', company.id), ('move_type', '=', 'out_invoice'), ('state', '=', 'posted'),
                                 ('payment_state', 'in', ('paid', 'in_payment', 'partial'))], order='invoice_date desc, id desc', limit=INVOICES):
            title = self.env._('Faktur %s', move.name) + (f' · {move.invoice_origin}' if move.invoice_origin else '')
            items.append({'move': move, 'kind': 'invoice', 'amount': move.amount_total - move.amount_residual, 'title': title})
        live = {request.source_move_id: request for request in Request.search([('source_move_id', 'in', [item['move'].id for item in items]), ('state', 'in', LIVE_STATES)])}
        visible = contact._requests()
        for item in items:
            request = live.get(item['move'])
            item.update(currency=item['move'].currency_id, date=item['move'].invoice_date or item['move'].date,
                        busy='' if not request else self.env._('Sudah diajukan di %s', request.name) if request in visible else self.env._('Sudah diajukan rekan Anda'))
        return [item for item in items if item['currency'].compare_amounts(item['amount'], 0) > 0]

    @api.model
    def _bank_lines(self, move):
        """Mutasi bank di balik sebuah dokumen: mutasinya sendiri, pembayaran yang sudah cocok, titipan dari kasus, atau pelunasan fakturnya."""
        move = move.sudo()
        found = move.statement_line_id | move.origin_payment_id.reconciled_statement_line_ids | self.env['clickerp.fund.case'].sudo().search([('reclass_move_id', 'in', move.ids)]).statement_line_id
        invoice = move.reversed_entry_id if move.move_type == 'out_refund' else move
        for paid in invoice.line_ids.matched_credit_ids.credit_move_id.move_id if invoice.move_type == 'out_invoice' else ():
            found |= paid.statement_line_id | paid.origin_payment_id.reconciled_statement_line_ids
        return found.filtered(lambda line: line.amount > 0)

    @api.model
    def _origin_account(self, move):
        """Rekening pengirim menurut bank, bila uangnya memang datang dari satu rekening yang diketahui. Selain itu None."""
        lines = self._bank_lines(move)
        numbers = {re.sub(r'\D', '', line.account_number or '') for line in lines}
        number = numbers.pop() if len(numbers) == 1 else ''
        if not 6 <= len(number) <= 25:
            return None
        return {'number': number, 'holder': lines[:1].partner_name or False, 'bank': lines[:1].partner_bank_id.bank_name or False}

    # ------------------------------------------------------------------ menambah dan mengganti
    @api.model
    def _invite(self, partner, sees_company=False):
        """Alamat pertama langsung berlaku karena petugas yang mengundang. Alamat pengganti selalu menunggu dan dibenarkan orang kedua."""
        self._need_finance()
        partner.ensure_one()
        partner.check_access('read')
        company, email = self.env.company, email_normalize(partner.email)
        if not email:
            raise guide_error(self.env, self.env._('%s belum punya satu alamat email yang benar. Lengkapi dulu di kontaknya.', partner.name),
                              'base.action_partner_form', self.env._('Buka Kontak'), res_id=partner.id)
        if any(user._is_internal() for user in partner.sudo().with_context(active_test=False).user_ids):
            raise UserError(self.env._('%s adalah karyawan, jadi tidak bisa diundang sebagai pelanggan.', partner.name))
        history = self.sudo().search([('company_id', '=', company.id), ('partner_id', '=', partner.id)])
        same = history.filtered(lambda contact: contact.email == email and contact.state != 'revoked')[:1]
        contact = (same or self._add(partner, email, company, waiting=bool(history))).with_env(self.env)
        if sees_company and not contact.sees_company:
            contact.sudo().sees_company = True
        return contact

    @api.model
    def _add(self, partner, email, company, waiting):
        now, active = fields.Datetime.now(), self.sudo().search([('company_id', '=', company.id), ('partner_id', '=', partner.id), ('state', '=', 'active')])
        contact = self.sudo().create({
            'company_id': company.id, 'partner_id': partner.id, 'email': email, 'known_name': active.known_name or partner.commercial_partner_id.name, 'added_by_id': self.env.uid,
            'state': 'waiting' if waiting else 'active', 'replaced': waiting, 'sees_company': active.sees_company,
            'active_from': now + timedelta(hours=company.sudo().money_contact_hours) if waiting else now, **({} if waiting else {'confirmed_by_id': self.env.uid, 'confirmed_at': now})})
        contact._event('contact_waiting' if waiting else 'contact_added', contact._masked())
        return contact

    def action_confirm(self):
        self.ensure_one()
        self._need_finance()
        self.sudo().lock_for_update()
        if self.state != 'waiting':
            raise UserError(self.env._('Alamat ini tidak sedang menunggu.'))
        if self.active_from > fields.Datetime.now():
            raise UserError(self.env._('Alamat ini baru diganti. Baru bisa dibenarkan %s, supaya pemilik alamat lama sempat memberi tahu bila bukan ia yang mengganti.',
                                       fields.Datetime.context_timestamp(self, self.active_from).strftime('%d/%m/%Y %H.%M')))
        if self.added_by_id == self.env.user:
            raise UserError(self.env._('Yang mengganti alamat tidak bisa membenarkannya sendiri. Minta rekan Keuangan lain.'))
        old = self.sudo().search([('company_id', '=', self.company_id.id), ('partner_id', '=', self.partner_id.id), ('state', '=', 'active')])
        old._drop(self.env._('diganti'))
        self.env.flush_all()        # indeks uniknya menghitung alamat lama sampai pencabutannya tersimpan
        self.sudo().write({'state': 'active', 'confirmed_by_id': self.env.uid, 'confirmed_at': fields.Datetime.now()})
        self._event('contact_confirmed', self._masked())
        return True

    def action_revoke(self):
        self._need_finance()
        for contact in self.filtered(lambda c: c.state != 'revoked'):
            contact._drop(self.env._('dicabut petugas'))
        return True

    def _drop(self, reason):
        for contact in self:
            contact.sudo().state = 'revoked'
            contact._void_codes()
            contact._event('contact_revoked', f'{contact._masked()} · {reason}')

    def _void_codes(self):
        self.env['clickerp.refund.challenge'].sudo().search([('contact_id', 'in', self.ids), ('spent', '=', False)]).spent = True


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def write(self, vals):
        result = super().write(vals)
        if 'email' in vals:
            self._refund_email_changed()
        return result

    def _refund_email_changed(self):
        """Email kontak berganti: kode yang beredar gugur, alamat lama diberi tahu, dan alamat baru menunggu dibenarkan. Kode tetap ke alamat lama."""
        Contact = self.env['clickerp.refund.contact'].sudo()
        for contact in Contact.search([('partner_id', 'in', self.ids), ('state', '=', 'active')]) if self.ids else Contact:
            email = email_normalize(contact.partner_id.email)
            waiting = Contact.search([('company_id', '=', contact.company_id.id), ('partner_id', '=', contact.partner_id.id), ('state', '=', 'waiting')])
            if email == contact.email:
                waiting.unlink()
                continue
            contact._void_codes()
            if not email or email in waiting.mapped('email'):
                continue
            waiting.unlink()
            Contact._add(contact.partner_id, email, contact.company_id, waiting=True)
            self.env.ref('clickerp_money_control.mail_template_contact_changed').clickerp_send(contact, contact.email, email_from=contact.company_id.email_formatted or None)
