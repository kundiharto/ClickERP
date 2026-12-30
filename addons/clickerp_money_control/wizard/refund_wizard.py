from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.navigation import guide_error

from ..models.refund_evidence import KINDS, REQUEST_KINDS
from ..models.refund_request import LIVE_STATES
from ..models.statement_line import FINANCE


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
        used = request.sudo().search([('source_move_id', '=', line.move_id.id), ('state', 'in', LIVE_STATES)], limit=1)
        if used:
            raise UserError(self.env._('Uang ini sudah terhubung ke %s. Bila dua pelanggan mengaku mengirimnya, tandai Disengketakan di kasusnya.', used.name))
        case = line.fund_case_ids or self.env['clickerp.fund.case']._open_for(line)
        if case.partner_id and case.partner_id.commercial_partner_id != request.partner_id:
            raise UserError(self.env._('Uang ini sudah dikonfirmasi milik %s.', case.partner_id.name))
        request.sudo().write({'source_move_id': line.move_id.id, 'fund_case_id': case.id})
        request._match_origin()
        request._event('refund_linked', f'{case.name} · {line._money_text()}', case=case.name, amount=line.amount)
        return request.action_open_case()


class RefundNew(models.TransientModel):
    """Pengajuan untuk pelanggan yang tidak memakai portal. Pelanggannya dipastikan orang lain sebelum pengajuannya bisa ditinjau."""
    _name = 'clickerp.refund.new'
    _description = 'Buatkan Pengajuan untuk Pelanggan'

    partner_id = fields.Many2one('res.partner', 'Pelanggan')
    company_id = fields.Many2one('res.company', required=True, readonly=True, default=lambda self: self.env.company)
    source_ids = fields.Many2many('account.move', compute='_compute_source_ids')
    source_move_id = fields.Many2one('account.move', 'Uangnya', domain="[('id', 'in', source_ids)]", help='Kredit, titipan, nota kredit, atau faktur terbayar milik pelanggan ini. Kosongkan untuk transfer yang belum ditemukan.')
    source_text = fields.Char('Menurut pembukuan', compute='_compute_source_text')
    kind = fields.Char(compute='_compute_source_text')
    currency_id = fields.Many2one('res.currency', compute='_compute_source_text')
    type_id = fields.Many2one('clickerp.refund.type', 'Jenis', domain="[('source', '=', kind)]", compute='_compute_type_id', store=True, readonly=False)
    amount = fields.Monetary('Nominal', help='Kosong = semua yang tersedia.')
    transfer_date = fields.Date('Tanggal transfer')
    reason = fields.Text('Alasan pelanggan')
    new_account = fields.Boolean('Ke rekening lain')
    bank = fields.Char('Nama bank')
    number = fields.Char('Nomor rekening')
    holder = fields.Char('Atas nama')
    dest_reason = fields.Char('Alasan memakai rekening lain')

    def _guest(self):
        return self.env['clickerp.refund.request']._guest(self.partner_id, self.company_id)

    def _source(self):
        return next((item for item in self._guest()._sources() if item['move'] == self.source_move_id), None) if self.partner_id and self.source_move_id else None

    @api.depends('partner_id')
    def _compute_source_ids(self):
        for wizard in self:
            wizard.source_ids = [(6, 0, [item['move'].id for item in wizard._guest()._sources() if not item['busy']])] if wizard.partner_id else False

    @api.depends('partner_id', 'source_move_id')
    def _compute_source_text(self):
        for wizard in self:
            source = wizard._source()
            wizard.kind = source['kind'] if source else 'none'
            wizard.currency_id = source['currency'] if source else wizard.company_id.currency_id
            wizard.source_text = f"{source['title']} · {source['date']:%d/%m/%Y} · {formatLang(self.env, source['amount'], currency_obj=source['currency'])}" if source else False

    @api.depends('kind')
    def _compute_type_id(self):
        for wizard in self:
            if wizard.type_id.source != wizard.kind:
                wizard.type_id = self.env['clickerp.refund.type'].search([('source', '=', wizard.kind)], limit=1)

    def action_confirm(self):
        self.ensure_one()
        Request = self.env['clickerp.refund.request']
        if not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._('Langkah ini dikerjakan Keuangan.'))
        if not self.partner_id:
            raise UserError(self.env._('Pilih pelanggannya.'))
        text = lambda amount: f'{amount:.2f}'.replace('.', ',')      # noqa: E731
        request = Request._portal_save(self._guest(), {
            'type': str(self.type_id.id), 'source': str(self.source_move_id.id) if self.source_move_id else '', 'amount': text(self.amount) if self.amount else '', 'reason': self.reason or '',
            'date': str(self.transfer_date or ''), 'dest': 'new' if self.new_account else 'origin', 'bank': self.bank or '', 'number': self.number or '', 'holder': self.holder or '',
            'dest_reason': self.dest_reason or ''}, staff=self.env.user)
        self.number = False     # nomor polosnya tidak perlu tertinggal di jendela ini
        if problem := request._blocked() or request._enter():
            raise UserError(problem)
        request = request.with_env(self.env)
        request._event('refund_created', self.partner_id.display_name)
        return {'type': 'ir.actions.act_window', 'name': request.name, 'res_model': request._name, 'res_id': request.id, 'view_mode': 'form', 'views': [(False, 'form')]}


class RefundManual(models.TransientModel):
    _name = 'clickerp.refund.manual'
    _description = 'Pastikan Pelanggan'

    request_id = fields.Many2one('clickerp.refund.request', required=True, readonly=True, ondelete='cascade')
    note = fields.Char('Bagaimana Anda memastikannya?')

    def action_confirm(self):
        self.ensure_one()
        request, note = self.request_id, (self.note or '').strip()
        request.action_manual_verify()      # hak, status, dan orangnya diperiksa lagi saat ini juga
        if not note:
            raise UserError(self.env._('Tulis caranya, misalnya “Ditelepon ke nomor yang tercatat sejak 2024”.'))
        request.sudo().write({'manual_by_id': self.env.uid, 'manual_note': note})
        request._event('manual_verified', note)
        request._advance()
        return {'type': 'ir.actions.act_window_close'}


class RefundUpload(models.TransientModel):
    _name = 'clickerp.refund.upload'
    _description = 'Tambah Berkas Pengajuan'

    request_id = fields.Many2one('clickerp.refund.request', required=True, readonly=True, ondelete='cascade')
    kind = fields.Selection(REQUEST_KINDS, 'Jenis')
    content = fields.Binary('Berkas', attachment=False)
    name = fields.Char('Nama berkas')

    def action_confirm(self):
        self.ensure_one()
        request = self.request_id
        request._need_finance('submitted', 'review', 'revise')
        if not request.staff_id or not self.kind or not self.content:
            raise UserError(self.env._('Pilih jenis dan berkasnya.'))
        request._add_file(self.kind, self.name, self.content.content)
        request._event('evidence_added', dict(KINDS)[self.kind])
        request._advance()
        self.sudo().unlink()        # salinan yang belum bersandi tidak disimpan
        return {'type': 'ir.actions.act_window_close'}


class RefundApprovers(models.TransientModel):
    """Manajer Keuangan menentukan penyetuju pengembalian dana tanpa menjadi administrator Persetujuan. Hanya kategori milik aturan pengembalian yang tersentuh."""
    _name = 'clickerp.refund.approvers'
    _description = 'Penyetuju Pengembalian'

    rule_id = fields.Many2one('clickerp.refund.rule', required=True, readonly=True, ondelete='cascade')
    extra = fields.Boolean(related='rule_id.extra')
    mode = fields.Selection([('any', 'Cukup salah satu'), ('all', 'Semuanya, bersamaan'), ('order', 'Semuanya, berurutan')], 'Yang harus menyetujui', default='any')
    line_ids = fields.One2many('clickerp.refund.approvers.line', 'wizard_id', 'Penyetuju')

    def action_confirm(self):
        self.ensure_one()
        self.rule_id.check_access('write')
        category, users = self.rule_id.sudo().category_id, self.line_ids.sorted(lambda line: (line.sequence, line.id)).user_id
        if not category.is_refund:
            raise guide_error(self.env, self.env._('Kategori ini dipakai transaksi lain. Ubah penyetujunya di Persetujuan ▸ Konfigurasi ▸ Kategori Persetujuan.'),
                              'clickerp_approvals.action_category', self.env._('Buka Kategori Persetujuan'))
        if any(user.share or not user.active for user in users):
            raise UserError(self.env._('Pilih karyawan yang akunnya masih aktif.'))
        category.write({'approver_ids': [(5, 0, 0), *((0, 0, {'user_id': user.id, 'sequence': 10 * index, 'required': self.mode != 'any'}) for index, user in enumerate(users, 1))],
                        'sequential': self.mode == 'order', 'approval_minimum': 1 if self.mode == 'any' else max(len(users), 1)})
        self.rule_id._log(self.env._('penyetuju: %s', ', '.join(users.mapped('name')) or '-'), approvers=users.mapped('login'), mode=self.mode)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'success', 'message': self.env._('Penyetuju tersimpan.'), 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}


class RefundApproversLine(models.TransientModel):
    _name = 'clickerp.refund.approvers.line'
    _description = 'Baris Penyetuju Pengembalian'
    _order = 'sequence, id'

    wizard_id = fields.Many2one('clickerp.refund.approvers', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    user_id = fields.Many2one('res.users', 'Nama', required=True, domain="[('share', '=', False)]")
