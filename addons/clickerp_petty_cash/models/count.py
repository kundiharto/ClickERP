from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error


class PettyCount(models.Model):
    """Hitungan uang di laci. Selisihnya dibukukan, dan yang di atas batas disetujui orang lain."""
    _name = 'clickerp.petty.count'
    _description = 'Hitungan Laci Kas'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'
    _rec_name = 'date'

    journal_id = fields.Many2one('account.journal', 'Laci', required=True, readonly=True, index=True, ondelete='restrict', domain="[('type', '=', 'cash')]")
    company_id = fields.Many2one(related='journal_id.company_id', store=True, index=True)
    currency_id = fields.Many2one('res.currency', compute='_compute_currency_id')
    date = fields.Date('Tanggal', required=True, default=fields.Date.context_today, readonly=True)
    book_balance = fields.Monetary('Saldo di Pembukuan', compute='_compute_book_balance', store=True, readonly=True)
    counted = fields.Monetary('Uang di Laci', help='Hasil hitungan uang kertas dan koin yang benar-benar ada di laci.')
    difference = fields.Monetary('Selisih', compute='_compute_difference', store=True, help='Negatif berarti uangnya kurang.')
    reason = fields.Char('Penyebab Selisih')
    state = fields.Selection([('draft', 'Sedang dihitung'), ('waiting', 'Menunggu persetujuan'), ('done', 'Selesai'), ('cancel', 'Dihitung ulang')], 'Status', default='draft', required=True, readonly=True, tracking=True, copy=False)
    counted_by = fields.Many2one('res.users', 'Dihitung oleh', default=lambda s: s.env.user, required=True, readonly=True)
    approved_by = fields.Many2one('res.users', 'Disetujui oleh', readonly=True, copy=False)
    move_id = fields.Many2one('account.move', 'Entri Selisih', readonly=True, copy=False)

    can_approve = fields.Boolean(compute='_compute_can_approve')

    _one_waiting = models.UniqueIndex("(journal_id) WHERE state = 'waiting'", 'Masih ada hitungan yang menunggu persetujuan untuk laci ini.')

    @api.depends('journal_id')
    def _compute_currency_id(self):
        for count in self:
            count.currency_id = count.journal_id.currency_id or count.journal_id.company_id.currency_id

    @api.depends('journal_id')
    def _compute_book_balance(self):
        """Dibekukan saat hitungannya disimpan, supaya selisihnya tidak berubah sendiri."""
        for count in self.filtered(lambda c: c.state == 'draft'):
            count.book_balance = count.journal_id and count.journal_id._petty_balance_now()

    @api.depends('counted', 'book_balance')
    def _compute_difference(self):
        for count in self:
            count.difference = (count.currency_id or self.env.company.currency_id).round(count.counted - count.book_balance)

    @api.depends('date', 'journal_id')
    def _compute_display_name(self):
        for count in self:
            count.display_name = self.env._('Hitungan %(j)s %(d)s', j=count.journal_id.name or '', d=fields.Date.to_string(count.date) or '')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:         # siapa yang menghitung menentukan siapa yang boleh menyetujui, jadi tidak bisa diisi sendiri
            vals_list = [{k: v for k, v in vals.items() if k not in ('counted_by', 'approved_by', 'state', 'move_id', 'book_balance')} for vals in vals_list]
        return super().create(vals_list)

    def action_submit(self):
        self.ensure_one()
        journal = self.journal_id
        if self.state != 'draft':
            raise UserError(self.env._('Hitungan ini sudah disimpan.'))
        if self.counted < 0:
            raise UserError(self.env._('Uang di laci tidak bisa kurang dari nol.'))
        waiting = journal._petty_waiting_now()
        if waiting:
            raise UserError(self.env._('Hitungan tanggal %s masih menunggu persetujuan selisihnya. Setujui dulu, atau buka hitungan itu lalu klik “Hitung Ulang”.', waiting.date))
        self.book_balance = journal._petty_balance_now()       # saldonya bisa bergerak selama uangnya dihitung
        if self.currency_id.is_zero(self.difference):
            self.sudo().state = 'done'
            return self._back()
        if not (self.reason or '').strip():
            raise UserError(self.env._('Ada selisih. Isi penyebabnya, misalnya bon yang hilang atau uang kembalian.'))
        if abs(self.difference) <= journal.petty_diff_limit:
            self._book()
        else:
            self.sudo().state = 'waiting'
            keeper = journal.petty_approver_id
            if keeper.active and keeper != self.counted_by:
                self.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=keeper.id, summary=self.env._('Putuskan selisih %s', journal.name))
        return self._back()

    def _back(self):
        return {'type': 'ir.actions.act_window_close'}

    def _book(self):
        """Bukukan selisihnya ke akun selisih kas yang diatur di jurnalnya."""
        self.ensure_one()
        journal = self.journal_id
        account = journal.loss_account_id if self.difference < 0 else journal.profit_account_id
        if not account:
            raise guide_error(self.env, self.env._('Akun selisih kas belum diisi. Isi Akun Laba dan Akun Rugi di jurnal %s.', journal.name),
                              'account.action_account_journal_form', self.env._('Buka Jurnalnya'), res_id=journal.id)
        line = journal._petty_record(self.date, self.env._('Selisih hitung laci: %s', self.reason.strip()), self.difference, account)
        self.sudo().write({'state': 'done', 'move_id': line.move_id.id})
        self.sudo().activity_ids.unlink()

    def _other_managers(self):
        """Manajer Keuangan selain yang menghitung. Akun administrator sistem tidak dihitung, karena tidak ada orang yang bekerja dengannya."""
        self.ensure_one()
        manager = self.env.ref('account.group_account_manager')
        system = self.env.ref('base.user_admin') + self.env.ref('base.user_root')
        return self.env['res.users'].sudo().search([('all_group_ids', 'in', manager.id), ('share', '=', False), ('company_ids', 'in', self.company_id.id),
                                                    ('id', 'not in', (self.counted_by + system).ids)])

    @api.depends_context('uid')
    @api.depends('state', 'counted_by')
    def _compute_can_approve(self):
        is_manager = self.env.user.has_group('account.group_account_manager')
        for count in self:
            count.can_approve = is_manager and count.state == 'waiting' and (count.counted_by != self.env.user or not count._other_managers())

    def action_approve(self):
        self.ensure_one()
        if self.state != 'waiting':
            raise UserError(self.env._('Tidak ada selisih yang menunggu di hitungan ini.'))
        if not self.env.user.has_group('account.group_account_manager'):
            raise UserError(self.env._('Selisih kas disetujui Manajer Keuangan.'))
        if self.counted_by == self.env.user and self._other_managers():
            raise UserError(self.env._('Anda sendiri yang menghitung lacinya, jadi selisihnya disetujui Manajer Keuangan lain.'))
        if self.currency_id.compare_amounts(self.journal_id._petty_balance_now(), self.book_balance):
            raise UserError(self.env._('Saldo kasnya sudah berubah sejak dihitung, jadi selisih ini tidak berlaku lagi. Klik “Hitung Ulang”, lalu hitung lagi lacinya.'))
        self.sudo().approved_by = self.env.user
        self._book()

    def action_recount(self):
        """Bonnya ketemu atau hitungannya keliru: selisih ini tidak dibukukan."""
        for count in self:
            if count.state != 'waiting':
                raise UserError(self.env._('Hanya hitungan yang masih menunggu yang bisa dihitung ulang.'))
            count.sudo().state = 'cancel'
            count.sudo().activity_ids.unlink()

    @api.ondelete(at_uninstall=False)
    def _keep_history(self):
        if any(count.state != 'draft' for count in self):
            raise UserError(self.env._('Hitungan laci disimpan sebagai riwayat.'))
