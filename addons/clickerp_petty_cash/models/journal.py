from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools.misc import clean_context

LINES_SHOWN = 80
RECEIPT_DAYS = 30


class AccountJournal(models.Model):
    """Jurnal kas adalah lacinya. Saldonya diambil dari akun kas, jadi pembayaran tunai dan entri lain ikut terhitung."""
    _inherit = 'account.journal'

    petty_direct = fields.Boolean('Bayar Tunai Langsung Mengurangi Kas', default=True,
                                  help='Uang tunai berpindah saat itu juga, jadi pembayaran dengan jurnal ini langsung masuk ke akun kasnya. '
                                       'Bila mati, pembayaran menunggu dulu di Pembayaran Dalam Proses, seperti pembayaran lewat bank.')
    petty_currency_id = fields.Many2one('res.currency', compute='_compute_petty_currency_id')
    petty_limit = fields.Monetary('Isi Laci Penuh', currency_field='petty_currency_id', help='Isi Ulang menawarkan jumlah yang mengembalikan laci ke angka ini.')
    petty_diff_limit = fields.Monetary('Selisih yang Boleh Langsung Dibukukan', currency_field='petty_currency_id', help='Selisih hitungan sampai angka ini langsung dibukukan. Di atasnya harus disetujui orang lain. 0 = selalu disetujui.')
    petty_approver_id = fields.Many2one('res.users', 'Penyetuju Selisih', domain="[('share', '=', False), ('company_ids', 'in', company_id)]",
                                        help='Mendapat tugas saat ada selisih. Kosong = semua Manajer Keuangan bisa menyetujuinya, tanpa tugas.')
    petty_count_days = fields.Integer('Hitung Laci Tiap (hari)', default=7, help='Layar Kas Kecil mengingatkan bila lacinya belum dihitung selama ini. 0 = tidak diingatkan.')

    petty_balance = fields.Monetary('Saldo Kas', currency_field='petty_currency_id', compute='_compute_petty')
    petty_line_ids = fields.One2many('account.move.line', compute='_compute_petty', string='Mutasi Kas')
    petty_no_receipt_count = fields.Integer('Belum Ada Bon', compute='_compute_petty', help='Pengeluaran 30 hari terakhir yang belum dilampiri bon.')
    petty_last_count = fields.Date('Terakhir Dihitung', compute='_compute_petty_count')
    petty_count_late = fields.Boolean(compute='_compute_petty_count')
    petty_waiting_id = fields.Many2one('clickerp.petty.count', 'Selisih Menunggu', compute='_compute_petty_count')

    _petty_numbers = models.Constraint('CHECK(petty_limit >= 0 AND petty_diff_limit >= 0 AND petty_count_days >= 0)', 'Angka Kas Kecil tidak boleh negatif.')

    @api.depends('currency_id', 'company_id.currency_id')
    def _compute_petty_currency_id(self):
        for journal in self:
            journal.petty_currency_id = journal.currency_id or journal.company_id.currency_id

    def _petty_domain(self):
        self.ensure_one()
        return Domain([('account_id', '=', self.default_account_id.id), ('parent_state', '=', 'posted'), ('company_id', '=', self.company_id.id)])

    def _petty_no_receipt_domain(self):
        self.ensure_one()
        since = fields.Date.context_today(self) - timedelta(days=RECEIPT_DAYS)
        return self._petty_domain() & Domain([('journal_id', '=', self.id), ('balance', '<', 0), ('date', '>=', since), ('payment_id', '=', False), ('move_id.attachment_ids', '=', False)])

    def _petty_balance_now(self):
        """Saldo menurut pembukuan saat ini. Dipakai untuk mengambil keputusan, jadi tidak boleh memakai nilai layar yang tersimpan sementara."""
        self.ensure_one()
        return self.env['account.move.line']._read_group(self._petty_domain(), aggregates=['amount_currency:sum' if self.currency_id else 'balance:sum'])[0][0] or 0.0

    def _petty_waiting_now(self):
        self.ensure_one()
        return self.env['clickerp.petty.count'].search([('journal_id', '=', self.id), ('state', '=', 'waiting')], limit=1)

    @api.depends_context('uid')
    def _compute_petty(self):
        Line = self.env['account.move.line']
        for journal in self:
            if journal.type != 'cash' or not journal.default_account_id:
                journal.petty_balance = journal.petty_no_receipt_count = 0
                journal.petty_line_ids = False
                continue
            domain = journal._petty_domain()
            journal.petty_balance = journal._petty_balance_now()
            journal.petty_line_ids = Line.search(domain, order='date desc, id desc', limit=LINES_SHOWN)
            journal.petty_no_receipt_count = Line.search_count(journal._petty_no_receipt_domain())

    @api.depends_context('uid')
    def _compute_petty_count(self):
        Count = self.env['clickerp.petty.count']
        today = fields.Date.context_today(self)
        for journal in self:
            last = Count.search([('journal_id', '=', journal.id), ('state', '=', 'done')], order='date desc, id desc', limit=1)
            journal.petty_last_count = last.date
            journal.petty_count_late = journal.type == 'cash' and bool(journal.petty_count_days) and (not last or last.date + timedelta(days=journal.petty_count_days) < today)
            journal.petty_waiting_id = journal._petty_waiting_now()

    # ------------------------------------------------------------------ pencatatan
    def _petty_record(self, date, purpose, amount, account):
        """Satu mutasi kas, langsung terposting. `amount` bertanda: masuk positif, keluar negatif."""
        self.ensure_one()
        return self.env['account.bank.statement.line'].with_context(clean_context(self.env.context)).create({
            'journal_id': self.id, 'date': date, 'payment_ref': purpose, 'amount': amount, 'counterpart_account_id': account.id})

    # ------------------------------------------------------------------ layar dan tombol
    def _petty_screen(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('clickerp_petty_cash.action_petty_drawers')
        return {**action, 'name': self.name, 'res_id': self.id, 'view_mode': 'form', 'views': [view for view in action['views'] if view[1] == 'form']}

    def action_petty_open(self):
        return self._petty_screen()

    def open_action(self):
        if self.type == 'cash' and not self.env.context.get('action_name'):
            return self._petty_screen()
        return super().open_action()

    def _petty_dialog(self, model, name):
        self.ensure_one()
        if self.type != 'cash':
            raise UserError(self.env._('Tombol ini hanya untuk jurnal kas.'))
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new', 'context': {'default_journal_id': self.id}}

    def action_petty_expense(self):
        return self._petty_dialog('clickerp.petty.expense', self.env._('Catat Pengeluaran'))

    def action_petty_refill(self):
        return self._petty_dialog('clickerp.petty.refill', self.env._('Isi Ulang'))

    def action_petty_count(self):
        return self._petty_dialog('clickerp.petty.count', self.env._('Hitung Laci'))

    def action_petty_counts(self):
        self.ensure_one()
        return {**self.env['ir.actions.actions']._for_xml_id('clickerp_petty_cash.action_petty_count'), 'domain': [('journal_id', '=', self.id)], 'context': {'create': False}}

    def action_petty_settings(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Atur %s', self.name), 'res_model': 'account.journal', 'res_id': self.id, 'view_mode': 'form',
                'views': [(self.env.ref('clickerp_petty_cash.view_petty_settings_form').id, 'form')], 'target': 'new'}

    def action_petty_waiting(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Selisih Menunggu'), 'res_model': 'clickerp.petty.count', 'res_id': self.petty_waiting_id.id, 'view_mode': 'form'}

    def _petty_lines_action(self, name, domain):
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': 'account.move.line', 'view_mode': 'list', 'domain': list(domain), 'context': {'create': False},
                'views': [(self.env.ref('clickerp_petty_cash.view_petty_line_list').id, 'list')]}

    def action_petty_all_lines(self):
        return self._petty_lines_action(self.env._('Semua Mutasi %s', self.name), self._petty_domain())

    def action_petty_no_receipt(self):
        return self._petty_lines_action(self.env._('Belum Ada Bon'), self._petty_no_receipt_domain())


class ActWindow(models.Model):
    _inherit = 'ir.actions.act_window'

    def _get_action_dict(self):
        """Menu Kas Kecil langsung membuka lacinya bila hanya ada satu. Daftarnya baru berguna bila lacinya lebih dari satu."""
        action = super()._get_action_dict()
        if self == self.env.ref('clickerp_petty_cash.action_petty_drawers', raise_if_not_found=False):
            drawers = self.env(su=False)['account.journal'].search([('type', '=', 'cash'), ('company_id', 'in', self.env.companies.ids)], limit=2)
            if len(drawers) == 1:
                action.update(res_id=drawers.id, view_mode='form', views=[view for view in action['views'] if view[1] == 'form'])
        return action


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    petty_running = fields.Monetary('Saldo', compute='_compute_petty_running', currency_field='company_currency_id')
    petty_receipt = fields.Selection([('yes', 'Ada'), ('no', 'Belum ada')], 'Bon', compute='_compute_petty_receipt')

    def _compute_petty_running(self):
        """Saldo akun sesudah baris ini, menurut urutan layar Kas Kecil: tanggal, lalu urutan pencatatan."""
        self.petty_running = 0.0
        for (account, company), lines in self.grouped(lambda l: (l.account_id, l.company_id)).items():
            ordered = lines.filtered(lambda l: l.parent_state == 'posted' and l._origin.id).sorted(lambda l: (l.date, l._origin.id))
            if not ordered:
                continue
            first = ordered[0]
            base = Domain([('account_id', '=', account.id), ('company_id', '=', company.id), ('parent_state', '=', 'posted')])
            before = base & (Domain('date', '<', first.date) | (Domain('date', '=', first.date) & Domain('id', '<', first._origin.id)))
            running = self._read_group(before, aggregates=['balance:sum'])[0][0] or 0.0
            wanted = {line._origin.id: line for line in ordered}
            between = self.search_fetch(base & Domain('date', '>=', first.date) & Domain('date', '<=', ordered[-1].date), ['balance', 'date'], order='date, id')
            for line in between:
                if (line.date, line.id) < (first.date, first._origin.id):
                    continue
                running += line.balance
                if line.id in wanted:
                    wanted[line.id].petty_running = running

    @api.depends('move_id.attachment_ids', 'balance')
    def _compute_petty_receipt(self):
        for line in self:
            line.petty_receipt = False if line.balance >= 0 else 'yes' if line.move_id.attachment_ids else 'no'

    def action_petty_open_entry(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': self.move_id.id, 'view_mode': 'form'}
