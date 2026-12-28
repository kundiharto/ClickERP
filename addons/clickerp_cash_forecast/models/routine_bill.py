"""Tagihan untuk pengeluaran rutin disiapkan sebagai draf sebelum waktunya, jadi tidak ada yang terlewat dan tidak ada yang diketik ulang."""
import logging
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .plan import TASK
from .sources import BILL_NEAR

_logger = logging.getLogger(__name__)
TERMS = ('amount', 'partner_id', 'account_id')      # yang diubah di sini mengalahkan isi tagihan sebelumnya
SAME = 0.25         # beda nilai yang masih dianggap tagihan yang sama
COPIED = ('display_type', 'name', 'product_id', 'product_uom_id', 'quantity', 'price_unit', 'discount', 'account_id', 'tax_ids', 'analytic_distribution')


class CashRoutine(models.Model):
    _inherit = 'clickerp.cash.routine'

    make_bill = fields.Boolean('Siapkan Tagihan', help='Draf tagihannya dibuat sendiri sebelum tanggalnya. Anda tinggal mencocokkan jumlahnya dengan tagihan pemasok, lalu mengonfirmasi.')
    bill_days = fields.Integer('Berapa Hari Sebelumnya', default=7)
    account_id = fields.Many2one('account.account', 'Akun Biaya', domain="[('account_type', 'in', ('expense', 'expense_other', 'expense_direct_cost', 'asset_prepayments')), ('company_ids', 'in', company_id)]",
                                 help='Kosong = mengikuti tagihan sebelumnya, atau akun bawaan jurnal pembelian.')
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', default=lambda self: self.env.user, domain="[('share', '=', False)]", help='Diingatkan di Pekerjaan Saya saat drafnya siap.')
    bill_ids = fields.One2many('account.move', 'cash_routine_id', 'Tagihan')
    bill_count = fields.Integer(compute='_compute_bill_count')
    last_billed = fields.Date('Disiapkan Sampai', readonly=True, copy=False)
    terms_after = fields.Integer(readonly=True, copy=False)      # tagihan sampai nomor ini dibuat sebelum isinya diubah

    @api.model_create_multi
    def create(self, vals_list):
        routines = super().create(vals_list)
        routines.filtered('make_bill')._start_billing()
        return routines

    def write(self, vals):
        start = self.filtered(lambda routine: not routine.make_bill) if vals.get('make_bill') else self.browse()
        before = {routine: [routine[name] for name in TERMS] for routine in self} if any(name in vals for name in TERMS) else {}
        result = super().write(vals)
        start._start_billing()
        for routine, old in before.items():
            if old != [routine[name] for name in TERMS] and routine.bill_ids:
                routine.terms_after = max(routine.bill_ids.ids)
        return result

    def _start_billing(self):
        """Yang disiapkan hanya sejak sakelarnya dinyalakan, bukan bulan-bulan yang sudah lewat."""
        yesterday = fields.Date.context_today(self) - timedelta(days=1)
        for routine in self:
            routine.last_billed = max(filter(None, [routine.last_billed, yesterday]))

    @api.constrains('make_bill', 'partner_id', 'direction', 'bill_days')
    def _check_make_bill(self):
        for routine in self.filtered('make_bill'):
            if routine.direction != 'out' or not routine.partner_id:
                raise ValidationError(self.env._('%s: isi “Dibayar ke” dulu supaya tagihannya bisa disiapkan. Pemasukan tidak dibuatkan tagihan.', routine.name))
            if not 0 <= routine.bill_days <= 60:
                raise ValidationError(self.env._('Tagihan disiapkan paling lama 60 hari sebelumnya.'))

    @api.depends('bill_ids')
    def _compute_bill_count(self):
        for routine in self:
            routine.bill_count = len(routine.bill_ids)

    def _bill_vals(self, day):
        """Meniru tagihan terakhirnya yang sudah dikonfirmasi: akun, pajak, dan jumlahnya. Yang pertama, dan yang isinya baru diubah, memakai isi baris ini."""
        self.ensure_one()
        head = {'move_type': 'in_invoice', 'company_id': self.company_id.id, 'partner_id': self.partner_id.id, 'invoice_date': day, 'date': day, 'invoice_payment_term_id': False, 'invoice_date_due': day,
                'cash_routine_id': self.id, 'cash_routine_date': day, 'invoice_origin': self.name}
        last = self.bill_ids.filtered(lambda bill: bill.state == 'posted' and bill.commercial_partner_id == self.partner_id.commercial_partner_id).sorted(lambda bill: (bill.cash_routine_date or bill.invoice_date, bill.id))[-1:]
        if last and last.id > self.terms_after:
            return {**head, 'currency_id': last.currency_id.id, 'invoice_line_ids': [Command.create({name: line._fields[name].convert_to_write(line[name], line) for name in COPIED}) for line in last.invoice_line_ids]}
        account = self.account_id or last.invoice_line_ids.account_id[:1]
        return {**head, 'invoice_line_ids': [Command.create({'name': self.name, 'quantity': 1, 'price_unit': self.amount, 'tax_ids': [Command.clear()], **({'account_id': account.id} if account else {})})]}

    def _same_period(self, one, other):
        """Dua tanggal dalam satu putaran: memindahkan tanggal 5 ke 20 tidak membuat bulan itu ditagih dua kali."""
        months = abs((one.year - other.year) * 12 + one.month - other.month)
        return {'once': True, 'week': one.isocalendar()[:2] == other.isocalendar()[:2], 'month': months == 0, 'quarter': months < 2, 'year': one.year == other.year}[self.repeat]

    def _bill_of(self, day, bills=None):
        """Tagihan pengeluaran ini untuk putaran itu, bila sudah ada dan tidak dibatalkan."""
        bills = self.bill_ids if bills is None else bills
        return bills.filtered(lambda bill: bill.state != 'cancel' and bill.cash_routine_date and self._same_period(bill.cash_routine_date, day))[:1]

    def _adopt(self, day):
        """Tagihan yang sudah dicatat orang untuk tanggal itu ditautkan, jadi satu tagihan hanya menggantikan satu pengeluaran.
        Ukurannya sama seperti di prakiraan, ditambah akun atau nilainya harus cocok: pemasok yang sama bisa menagih hal lain."""
        near = timedelta(days=BILL_NEAR[self.repeat])
        accounts = self.account_id or self.bill_ids.invoice_line_ids.account_id
        found = self.env['account.move'].search([('company_id', '=', self.company_id.id), ('move_type', 'in', ('in_invoice', 'in_receipt')), ('state', '!=', 'cancel'), ('cash_routine_id', '=', False),
                                                 ('commercial_partner_id', '=', self.partner_id.commercial_partner_id.id), ('invoice_date_due', '>=', day - near), ('invoice_date_due', '<=', day + near)])
        gap = lambda bill: min(abs(abs(value) - self.amount) for value in (bill.amount_total_signed, bill.amount_untaxed_signed))
        found = found.filtered(lambda bill: gap(bill) <= self.amount * SAME or (accounts and bill.invoice_line_ids.account_id & accounts)).sorted(lambda bill: (gap(bill), abs((bill.invoice_date_due - day).days)))[:1]
        if found:
            found.write({'cash_routine_id': self.id, 'cash_routine_date': day})
            found.message_post(body=self.env._('Dihitung sebagai tagihan untuk pengeluaran rutin “%s”, jadi drafnya tidak dibuat lagi.', self.name))
        return found

    def _make_bill(self, day):
        bill = self.env['account.move'].create(self._bill_vals(day))
        bill.message_post(body=self.env._('Disiapkan dari pengeluaran rutin “%s”. Cocokkan jumlah, pajak, dan nomor tagihannya, lalu konfirmasi.', self.name))
        if self.user_id.active:
            bill.activity_schedule(TASK[0], date_deadline=day, user_id=self.user_id.id, summary=self.env._('Periksa dan konfirmasi tagihan %s', self.name))
        self.last_billed = max(filter(None, [self.last_billed, day]))
        return bill

    def _prepare_bills(self, today):
        """Satu tagihan untuk setiap tanggal yang sudah dekat. Yang tagihannya sudah ada dilewati."""
        for routine in self:
            routine = routine.with_company(routine.company_id)
            start = routine.last_billed + timedelta(days=1) if routine.last_billed else today
            for day in routine._dates(start, today + timedelta(days=routine.bill_days)):
                if not routine._bill_of(day) and not routine._adopt(day):
                    routine._make_bill(day)
                routine.last_billed = day

    @api.model
    def _cron_bills(self):
        today = fields.Date.context_today(self.with_context(tz=self.env.context.get('tz') or 'Asia/Jakarta'))
        for routine in self.sudo().search([('make_bill', '=', True), ('partner_id', '!=', False)]):
            try:
                with self.env.cr.savepoint():
                    routine._prepare_bills(today)
            except Exception as error:  # noqa: BLE001 satu yang gagal tidak menahan yang lain
                _logger.exception('Tagihan rutin %s gagal disiapkan', routine.id)
                routine._tell_failure(error)
            self.env['ir.cron']._commit_progress(1)

    def _tell_failure(self, error):
        """Satu tugas untuk penanggung jawabnya selama masih gagal."""
        summary = self.env._('Tagihan rutin “%s” belum bisa disiapkan', self.name)
        if self.user_id.active and not self.partner_id.activity_ids.filtered(lambda task: task.summary == summary):
            note = str(error) if isinstance(error, (UserError, ValidationError)) else self.env._('Buat tagihannya sendiri, lalu beri tahu administrator.')
            self.partner_id.activity_schedule(TASK[0], user_id=self.user_id.id, summary=summary, note=note)

    def action_prepare_now(self):
        """Draf untuk putaran terdekat yang belum punya tagihan, juga bila drafnya dulu dihapus atau tanggalnya masih jauh."""
        self.ensure_one()
        routine, today = self.with_company(self.company_id), fields.Date.context_today(self)
        bill = self.bill_ids.filtered(lambda move: move.state == 'draft').sorted('cash_routine_date')[:1]
        if not bill:
            since = max(filter(None, [today - timedelta(days=BILL_NEAR[self.repeat]), min(filter(None, [self.last_billed, today]))]))
            day = next((day for day in self._dates(since, today + relativedelta(months=13)) if not self._bill_of(day)), None)
            if not day:
                raise UserError(self.env._('“%s” tidak punya tanggal berikutnya yang belum ditagih.', self.name))
            bill = routine._make_bill(day)
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': bill.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def action_view_bills(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tagihan %s', self.name), 'res_model': 'account.move', 'view_mode': 'list,form', 'domain': [('cash_routine_id', '=', self.id)],
                'context': {'default_move_type': 'in_invoice', 'create': False}}


class AccountMove(models.Model):
    _inherit = 'account.move'

    cash_routine_id = fields.Many2one('clickerp.cash.routine', 'Pengeluaran Rutin', readonly=True, copy=False, index='btree_not_null', ondelete='set null')
    cash_routine_date = fields.Date('Untuk Tanggal', readonly=True, copy=False)
