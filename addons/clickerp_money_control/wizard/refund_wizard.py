from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError


class RefundInvite(models.TransientModel):
    _name = 'clickerp.refund.invite'
    _description = 'Undang Pelanggan ke Portal Pengembalian'

    partner_id = fields.Many2one('res.partner', 'Orangnya', domain="[('is_company', '=', False)]", help='Orang yang akan mengajukan, bukan perusahaannya. Pelanggan perorangan boleh langsung dipilih.')
    email = fields.Char('Email', related='partner_id.email')
    sees_company = fields.Boolean('Kontak keuangan perusahaannya', help='Melihat juga pengajuan rekannya di perusahaan yang sama.')

    def action_confirm(self):
        """Mencatat alamat penerima kode, lalu membuat akun portalnya bila belum ada."""
        self.ensure_one()
        if not self.partner_id:
            raise UserError(self.env._('Pilih orangnya.'))
        contact = self.env['clickerp.refund.contact']._invite(self.partner_id, self.sees_company)
        if not any(user._is_portal() for user in self.partner_id.sudo().user_ids):
            row = self.env['portal.wizard'].create({'partner_ids': [(6, 0, self.partner_id.ids)]}).user_ids.filtered(lambda r: r.partner_id == self.partner_id)
            if row.email_state != 'ok':
                raise UserError(self.env._('Alamat %s sudah dipakai akun lain. Pakai alamat email lain untuk orang ini.', self.partner_id.email))
            row.action_grant_access()
        message = self.env._('%s sudah diundang.', contact.partner_id.name) if contact.state == 'active' else self.env._('Alamatnya baru, jadi menunggu dibenarkan rekan Keuangan lain.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success' if contact.state == 'active' else 'warning', 'message': message, 'next': {'type': 'ir.actions.act_window_close'}}}


class RefundReply(models.TransientModel):
    _name = 'clickerp.refund.reply'
    _description = 'Jawab Pengajuan'

    request_id = fields.Many2one('clickerp.refund.request', required=True, readonly=True, ondelete='cascade')
    kind = fields.Selection([('revise', 'Minta dilengkapi'), ('reject', 'Tolak'), ('message', 'Pesan')], required=True, readonly=True)
    message = fields.Text('Pesan untuk pelanggan', help='Terkirim ke emailnya dan tampil di portalnya. Jangan tulis nama penyetuju atau dugaan Anda di sini.')
    note = fields.Text('Alasan internal', help='Tidak pernah terlihat pelanggan.')

    def action_confirm(self):
        self.ensure_one()
        request, message, note = self.request_id, (self.message or '').strip(), (self.note or '').strip()
        request._need_finance(*{'revise': ('submitted', 'review'), 'reject': ('submitted', 'review', 'revise'), 'message': ('submitted', 'review', 'revise')}[self.kind])
        if not message:
            raise UserError(self.env._('Tulis pesan untuk pelanggannya.'))
        if self.kind == 'reject' and not note:
            raise UserError(self.env._('Tulis juga alasan internalnya. Pelanggan tidak melihatnya.'))
        target = request.sudo()
        target.write({'customer_message': message, 'internal_note': '\n'.join(filter(None, [target.internal_note, note])) or False})
        if self.kind == 'reject':
            target._close('rejected', 'refund_rejected', note)
        else:
            if self.kind == 'revise':
                target.write({'state': 'revise', 'verified_at': False})
            request._event(f'refund_{self.kind}', message, note=note)
        target._tell_customer(message)
        return {'type': 'ir.actions.act_window_close'}


class RefundLink(models.TransientModel):
    """Menghubungkan pengakuan pelanggan dengan uang yang benar-benar ada di mutasi bank. Pembukuannya tetap lewat kasus Dana Masuk."""
    _name = 'clickerp.refund.link'
    _description = 'Hubungkan Pengajuan dengan Uangnya'

    request_id = fields.Many2one('clickerp.refund.request', required=True, readonly=True, ondelete='cascade')
    company_id = fields.Many2one(related='request_id.company_id')
    currency_id = fields.Many2one(related='request_id.currency_id')
    requested_amount = fields.Monetary('Menurut pelanggan', related='request_id.requested_amount')
    transfer_date = fields.Date('Tanggal menurut pelanggan', related='request_id.transfer_date')
    line_id = fields.Many2one('account.bank.statement.line', 'Uang masuk', compute='_compute_line_id', store=True, readonly=False,
                              domain="[('company_id', '=', company_id), ('amount', '>', 0), ('is_reconciled', '=', False)]")
    line_text = fields.Char('Menurut bank', compute='_compute_line_text')
    count = fields.Integer(compute='_compute_line_id', store=True)

    @api.depends('request_id')
    def _compute_line_id(self):
        """Terpilih sendiri hanya bila tepat satu uang masuk yang nominalnya sama dan tanggalnya berdekatan."""
        for wizard in self:
            request = wizard.request_id
            lines = self.env['account.bank.statement.line'].search([
                ('company_id', '=', request.company_id.id), ('amount', '=', request.requested_amount), ('is_reconciled', '=', False),
                ('date', '>=', request.transfer_date - timedelta(days=1)), ('date', '<=', request.transfer_date + timedelta(days=5))], limit=20)
            wizard.count, wizard.line_id = len(lines), lines if len(lines) == 1 else False

    @api.depends('line_id')
    def _compute_line_text(self):
        for wizard in self:
            line = wizard.line_id
            wizard.line_text = ' · '.join(filter(None, [line._money_text(), line.partner_name, line.clickerp_bank_ref])) if line else False

    def action_confirm(self):
        self.ensure_one()
        request, line = self.request_id, self.line_id
        request._need_finance('submitted', 'review', 'revise')
        if not line:
            raise UserError(self.env._('Pilih uang masuknya.'))
        if request.source_move_id or line.amount <= 0 or line.company_id != request.company_id:
            raise UserError(self.env._('Uang ini tidak bisa dihubungkan ke pengajuan itu. Muat ulang halamannya.'))
        used = request.sudo().search([('source_move_id', '=', line.move_id.id), ('state', 'in', ('submitted', 'review', 'revise'))], limit=1)
        if used:
            raise UserError(self.env._('Uang ini sudah terhubung ke %s. Bila dua pelanggan mengaku mengirimnya, tandai Disengketakan di kasusnya.', used.name))
        case = line.fund_case_ids or self.env['clickerp.fund.case']._open_for(line)
        if case.partner_id and case.partner_id.commercial_partner_id != request.partner_id:
            raise UserError(self.env._('Uang ini sudah dikonfirmasi milik %s.', case.partner_id.name))
        request.sudo().write({'source_move_id': line.move_id.id, 'fund_case_id': case.id})
        request._event('refund_linked', f'{case.name} · {line._money_text()}', case=case.name, amount=line.amount)
        return request.action_open_case()
