"""Uang di balik jaminan: biaya provisi dan setoran yang nanti kembali. Bukunya tetap jurnal biasa, disiapkan sebagai draf untuk diperiksa Keuangan."""
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error

from .bond import FINANCE

STEPS = [('out', 'Biaya dan setoran jaminan'), ('back', 'Uang jaminan kembali'), ('claim', 'Jaminan dicairkan')]
MONEY = [('plan', 'Belum Dibukukan'), ('part', 'Sebagian Dibukukan'), ('held', 'Belum Kembali'), ('back', 'Sudah Kembali'), ('lost', 'Dicairkan')]
NEEDS = {'out': ('payment_account_id',), 'back': ('payment_account_id', 'deposit_account_id'), 'claim': ('loss_account_id',)}


class AccountMove(models.Model):
    _inherit = 'account.move'

    bond_id = fields.Many2one('clickerp.tender.bond', 'Jaminan Tender', readonly=True, copy=False, index='btree_not_null', ondelete='restrict')
    bond_step = fields.Selection(STEPS, readonly=True, copy=False)
    bond_fee = fields.Float(readonly=True, copy=False)           # yang disiapkan di jurnal ini, dalam mata uang jaminannya
    bond_deposit = fields.Float(readonly=True, copy=False)

    _bond_draft_once = models.UniqueIndex("(bond_id, bond_step) WHERE state = 'draft' AND bond_id IS NOT NULL AND reversed_entry_id IS NULL", 'Draf jurnal untuk jaminan ini sudah ada. Selesaikan draf itu dulu.')

    def _reverse_moves(self, default_values_list=None, cancel=False):
        """Jurnal pembaliknya ikut tercatat di jaminannya, supaya uangnya kembali terbaca belum dibukukan."""
        values = default_values_list or [{} for _move in self]
        for move, vals in zip(self, values):
            if move.bond_id:
                vals.update(bond_id=move.bond_id.id, bond_step=move.bond_step, bond_fee=-move.bond_fee, bond_deposit=-move.bond_deposit)
        return super()._reverse_moves(values, cancel=cancel)

    def _post(self, soft=True):
        posted = super()._post(soft)
        posted.sudo().filtered(lambda m: m.bond_step == 'back').bond_id._money_returned()
        return posted


class TenderBond(models.Model):
    _inherit = 'clickerp.tender.bond'

    fee = fields.Monetary('Biaya Provisi', tracking=True, copy=False, help='Biaya penerbitannya. Tidak kembali.')
    deposit = fields.Monetary('Uang yang Ditahan', compute='_compute_deposit', store=True, readonly=False, precompute=True, tracking=True, copy=False, help='Setoran jaminan di bank atau asuransi, atau uang jaminannya sendiri bila tunai. Uang ini harus kembali.')
    fee_total = fields.Monetary('Seluruh Biaya', compute='_compute_totals', store=True)
    deposit_total = fields.Monetary('Seluruh Uang yang Ditahan', compute='_compute_totals', store=True)
    company_currency_id = fields.Many2one(related='company_id.currency_id', string='Mata Uang Perusahaan')
    booked_account_id = fields.Many2one('account.account', readonly=True, copy=False, ondelete='restrict')
    move_ids = fields.One2many('account.move', 'bond_id', 'Jurnal', readonly=True)
    move_count = fields.Integer(compute='_compute_move_count', compute_sudo=True)
    money_back_on = fields.Date('Uang Kembali Tanggal', readonly=True, copy=False)
    deposit_closed = fields.Monetary(readonly=True, copy=False)       # setoran yang kembali tanpa pernah dibukukan
    held = fields.Monetary('Belum Kembali', compute='_compute_held', store=True, compute_sudo=True, currency_field='company_currency_id', help='Uang jaminan yang masih di luar, dalam mata uang perusahaan.')
    money_state = fields.Selection(MONEY, 'Uangnya', compute='_compute_held', store=True, compute_sudo=True)
    to_book = fields.Boolean(compute='_compute_to_book', store=True, compute_sudo=True)

    @api.depends('form', 'amount')
    def _compute_deposit(self):
        """Jaminan tunai berarti seluruh nilainya ditahan."""
        for bond in self:
            if bond.state == 'draft' and bond.form == 'cash':
                bond.deposit = bond.amount
            else:
                bond.deposit = 0 if bond._origin.form == 'cash' and bond.form != 'cash' else bond.deposit

    @api.depends('fee', 'deposit', 'extension_ids.fee', 'extension_ids.deposit')
    def _compute_totals(self):
        for bond in self:
            bond.fee_total = bond.fee + sum(bond.extension_ids.mapped('fee'))
            bond.deposit_total = bond.deposit + sum(bond.extension_ids.mapped('deposit'))

    @api.depends('move_ids')
    def _compute_move_count(self):
        for bond in self:
            bond.move_count = len(bond.move_ids)

    def _live(self, *steps):
        return self.sudo().move_ids.filtered(lambda m: m.state != 'cancel' and m.bond_step in steps)

    def _unbooked(self):
        """(biaya, setoran) yang belum ada jurnalnya."""
        moves = self._live('out')
        return max(self.fee_total - sum(moves.mapped('bond_fee')), 0), max(self.deposit_total - sum(moves.mapped('bond_deposit')) - self.deposit_closed, 0)

    @api.depends('fee_total', 'deposit_total', 'deposit_closed', 'move_ids.state', 'move_ids.bond_step', 'move_ids.bond_fee', 'move_ids.bond_deposit')
    def _compute_to_book(self):
        for bond in self:
            bond.to_book = bool(bond.currency_id) and any(not bond.currency_id.is_zero(value) for value in bond._unbooked())

    @api.depends('deposit_total', 'deposit_closed', 'state', 'currency_id', 'date_issue', 'booked_account_id', 'move_ids.state', 'move_ids.bond_step', 'move_ids.bond_deposit', 'move_ids.line_ids.balance', 'move_ids.line_ids.account_id')
    def _compute_held(self):
        """Saldo di pembukuan ditambah setoran yang jurnalnya belum diposting, supaya uang yang masih di luar selalu terlihat seluruhnya."""
        for bond in self:
            posted, local = bond.move_ids.filtered(lambda m: m.state == 'posted'), bond.company_id.currency_id
            if bond.state == 'draft' or not bond.currency_id:
                bond.held, bond.money_state = 0, False
                continue
            booked = sum(posted.filtered(lambda m: m.bond_step == 'out').mapped('bond_deposit'))
            balance = max(sum(posted.line_ids.filtered(lambda l: l.account_id == bond.booked_account_id).mapped('balance')), 0) if booked else 0
            waiting = max(bond.deposit_total - booked - bond.deposit_closed, 0)
            waiting = 0 if bond.currency_id.is_zero(waiting) else bond.currency_id._convert(waiting, local, bond.company_id, bond.date_issue or fields.Date.today())
            lost = bond.state == 'claimed'
            bond.held = balance + (waiting if not lost or balance else 0)       # yang dicairkan dan tidak pernah dibukukan tidak ditunggu lagi
            if bond.held:
                bond.money_state = 'plan' if local.is_zero(balance) and not booked else 'part' if waiting else 'held'
            else:
                bond.money_state = False if not bond.deposit_total else 'lost' if lost else 'back'

    # ------------------------------------------------------------------ jurnal
    def _need_finance(self):
        if not self.env.su and not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._('Uang jaminan dicatat oleh Keuangan.'))

    def _setup(self, step, fee=0, deposit=0):
        """Aturan yang sudah lengkap untuk langkah ini, atau galat yang menyebut persis apa yang kurang."""
        rule = self.env['clickerp.tender.bond.rule']._for(self.company_id)
        names = ['journal_id', *NEEDS[step]]
        if step == 'out':
            names += ['fee_account_id'] * bool(fee) + ['deposit_account_id'] * bool(deposit)
        missing = [rule._fields[name]._description_string(self.env) for name in names if not rule[name]]
        if missing:
            raise guide_error(self.env, self.env._('Jurnalnya belum bisa disiapkan karena ini belum diisi: %s. Lengkapi di Keuangan & Akuntansi ▸ Konfigurasi ▸ Jaminan Tender.', ', '.join(missing)),
                              'clickerp_tender_bond.action_rule', self.env._('Buka Pengaturan Jaminan'))
        return rule

    def _draft_entry(self, step, rows, **vals):
        """`rows`: [(akun, nilai dalam mata uang jaminan, nilai dalam mata uang perusahaan, keterangan)]."""
        bond, rule = self.sudo(), self.env['clickerp.tender.bond.rule']._for(self.company_id)
        label = dict(STEPS)[step]
        move = self.env['account.move'].sudo().with_company(bond.company_id).create({
            'move_type': 'entry', 'journal_id': rule.journal_id.id, 'date': bond.company_id._clickerp_local_day(), 'ref': f'{bond.name} · {label} · {bond.partner_id.name}', 'bond_id': bond.id, 'bond_step': step, **vals,
            'line_ids': [Command.create({'account_id': account.id, 'name': text, 'partner_id': partner.commercial_partner_id.id, 'currency_id': bond.currency_id.id, 'amount_currency': value, 'balance': balance})
                         for account, value, balance, text, partner in rows]})
        self.message_post(body=self.env._('Draf jurnal %s disiapkan untuk diperiksa Keuangan.', label.lower()))
        return self._open_move(move)

    def _open_move(self, move):
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': move.id, 'views': [(False, 'form')]}

    def _local(self, value):
        return self.currency_id._convert(value, self.company_id.currency_id, self.company_id, self.company_id._clickerp_local_day())

    def _start_entry(self, step):
        """Dikunci supaya dua orang tidak menyiapkan jurnal yang sama. Draf yang belum diposting dibuka lagi, bukan dibuat baru."""
        self.ensure_one()
        self._need_finance()
        self.check_access('read')
        self._turn()
        return self._live(step).filtered(lambda m: m.state == 'draft')[:1]

    def action_book_out(self):
        waiting = self._start_entry('out')
        if waiting:
            return self._open_move(waiting)
        bond, _ = self.sudo(), self.env._
        fee, deposit = bond._unbooked()
        if bond.currency_id.is_zero(fee + deposit):
            raise UserError(_('Tidak ada biaya atau setoran yang belum dibukukan. Isi dulu Biaya Provisi atau Uang yang Ditahan.'))
        rule, taker = bond._setup('out', fee, deposit), bond.partner_id if bond.form == 'cash' or not bond.issuer_id else bond.issuer_id
        rows = []
        if deposit:
            bond.booked_account_id = bond.booked_account_id or rule.deposit_account_id
            rows.append((bond.booked_account_id, deposit, bond._local(deposit), _('Uang jaminan %s', bond.number or bond.name), taker))
        if fee:
            rows.append((rule.fee_account_id, fee, bond._local(fee), _('Biaya provisi %s', bond.number or bond.name), taker))
        rows.append((rule.payment_account_id, -(fee + deposit), -sum(row[2] for row in rows), _('Pembayaran %s', bond.name), taker))
        return self._draft_entry('out', rows, bond_fee=fee, bond_deposit=deposit)

    def _closing_rows(self, account, text):
        """Kebalikan dari saldo yang benar-benar tercatat, termasuk kursnya."""
        bond = self.sudo()
        lines = bond._live('out', 'back', 'claim').filtered(lambda m: m.state == 'posted').line_ids.filtered(lambda l: l.account_id == bond.booked_account_id)
        value, balance = sum(lines.mapped('amount_currency')), sum(lines.mapped('balance'))
        partner = lines.partner_id[:1]
        return [(account, value, balance, text, partner), (bond.booked_account_id, -value, -balance, text, partner)]

    def _need_posted(self):
        if self.sudo().money_state == 'part':
            raise UserError(self.env._('Masih ada tambahan setoran yang belum diposting. Klik “Siapkan Jurnal Setoran” dan posting dulu, supaya yang kembali dicatat seluruhnya.'))
        if self.sudo().money_state != 'held':
            raise UserError(self.env._('Setorannya belum diposting di pembukuan. Posting dulu jurnal setorannya, atau klik “Uang Sudah Kembali” bila uangnya tidak dibukukan lewat sini.'))

    def action_book_back(self):
        waiting = self._start_entry('back')
        if waiting:
            return self._open_move(waiting)
        if self.state not in ('release', 'returned', 'expired'):
            raise UserError(self.env._('Tandai dulu jaminannya boleh ditarik.'))
        self._need_posted()
        rule = self._setup('back')
        return self._draft_entry('back', self._closing_rows(rule.payment_account_id, self.env._('Uang jaminan %s kembali', self.number or self.name)))

    def action_book_claim(self):
        waiting = self._start_entry('claim')
        if waiting:
            return self._open_move(waiting)
        if self.state != 'claimed':
            raise UserError(self.env._('Jaminan ini tidak dicairkan.'))
        self._need_posted()
        rule = self._setup('claim')
        return self._draft_entry('claim', self._closing_rows(rule.loss_account_id, self.env._('Jaminan %s dicairkan', self.number or self.name)))

    def action_money_back(self):
        """Bagi yang membukukan uangnya di luar tombol ini."""
        self._start_entry('back')
        bond = self.sudo()
        if bond.money_state != 'plan':
            raise UserError(self.env._('Setorannya sudah dibukukan. Klik “Siapkan Jurnal Uang Kembali”.'))
        waiting = bond._live('out').filtered(lambda m: m.state == 'draft')
        waiting.button_cancel()         # setorannya sudah kembali; biayanya masih bisa dibukukan sendiri
        bond.write({'money_back_on': bond.company_id._clickerp_local_day(), 'deposit_closed': bond.deposit_total})
        if waiting:
            bond.message_post(body=self.env._('Draf jurnal setorannya dibatalkan, karena uangnya sudah kembali tanpa dibukukan.'))
        bond._money_returned()
        return True

    def _money_returned(self):
        for bond in self.sudo().filtered(lambda b: not b.held):
            bond._forget()
            if bond.form == 'cash' and bond.state in ('release', 'expired'):
                bond._go('returned', returned_on=bond.company_id._clickerp_local_day())
            bond.message_post(body=self.env._('Uang jaminannya sudah kembali.'), partner_ids=bond._owner().partner_id.ids)

    def action_open_moves(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Jurnal Jaminan'), 'res_model': 'account.move', 'domain': [('bond_id', '=', self.id)], 'views': [(False, 'list'), (False, 'form')]}
