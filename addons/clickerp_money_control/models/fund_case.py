"""Kasus dana masuk: uang yang tidak selesai lewat pencocokan biasa, sampai jelas pemiliknya dan ke mana uangnya.

Sebagian besar statusnya dihitung dari jurnalnya, supaya tidak pernah berbeda dari pembukuan. Pembukuan sendiri tetap lewat mesin rekonsiliasi."""
from datetime import timedelta

from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, LockError, UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.navigation import guide_error

from .matching import LEVELS
from .statement_line import FINANCE

WORK = [('new', 'Belum Dikerjakan'), ('investigating', 'Diselidiki'), ('disputed', 'Disengketakan')]
STATES = [('new', 'Baru'), ('candidate', 'Ada Kandidat'), ('matching', 'Sedang Dicocokkan'), ('investigating', 'Sedang Diselidiki'), ('unresolved', 'Belum Terpecahkan'),
          ('disputed', 'Disengketakan'), ('identified', 'Teridentifikasi'), ('closed', 'Selesai')]
FINDINGS = [('paid_invoice', 'Faktur sudah lunas'), ('duplicate', 'Mungkin bayar ganda'), ('overpaid', 'Lebih bayar')]
BASIS = [('account', 'Rekening pengirimnya terdaftar'), ('reference', 'Nomor dokumen di keterangan'), ('proof', 'Bukti transfer dari pelanggan'), ('sales', 'Jawaban penjualan'),
         ('other', 'Lainnya')]
AGES = [('1', '0–7 hari'), ('2', '8–30 hari'), ('3', '31–90 hari'), ('4', 'Lebih dari 90 hari')]
EDITABLE = {'user_id', 'deadline'}      # yang lain hanya berubah lewat tombolnya
TODO = 'mail.mail_activity_data_todo'
BATCH = 100


class FundCase(models.Model):
    _name = 'clickerp.fund.case'
    _description = 'Dana Masuk'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char('Nomor', required=True, readonly=True, default='/', copy=False)
    statement_line_id = fields.Many2one('account.bank.statement.line', 'Mutasi Bank', required=True, readonly=True, index=True, ondelete='cascade', groups='account.group_account_readonly')
    # Disalin dari mutasinya, supaya orang yang ditanya bisa membacanya tanpa hak ke mutasi bank.
    company_id = fields.Many2one(related='statement_line_id.company_id', store=True, index=True)
    journal_id = fields.Many2one(related='statement_line_id.journal_id', store=True, string='Rekening')
    date = fields.Date(related='statement_line_id.date', store=True, index=True, string='Tanggal')
    label = fields.Char(related='statement_line_id.payment_ref', store=True, string='Keterangan Bank')
    sender_name = fields.Char(related='statement_line_id.partner_name', store=True, string='Nama Pengirim')
    sender_account = fields.Char(related='statement_line_id.account_number', string='Rekening Pengirim', groups='account.group_account_readonly')
    bank_ref = fields.Char(related='statement_line_id.clickerp_bank_ref', string='Referensi Bank', groups='account.group_account_readonly')
    currency_id = fields.Many2one('res.currency', 'Mata Uang', compute='_compute_amount', store=True)
    amount = fields.Monetary('Jumlah', compute='_compute_amount', store=True)
    open_amount = fields.Monetary('Belum Selesai', compute='_compute_state', store=True, help='Bagian yang masih di akun penampung, di akun dana belum teridentifikasi, atau masih dititipkan.')

    state = fields.Selection(STATES, 'Status', compute='_compute_state', store=True, index=True, tracking=True)
    work_state = fields.Selection(WORK, 'Tahap Kerja', default='new', required=True, readonly=True, copy=False)
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', tracking=True, index=True, domain="[('share', '=', False), ('company_ids', 'in', company_id)]")
    deadline = fields.Date('Tenggat', tracking=True, help='Lewat dari tanggal ini tanpa pemilik, kasusnya menjadi Belum Terpecahkan.')
    age = fields.Selection(AGES, 'Umur', compute='_compute_age', store=True)

    level = fields.Selection(LEVELS, 'Kecocokan', readonly=True, copy=False, help='Persis dan Kuat bisa langsung dicocokkan. Mungkin dan Lemah perlu ditanyakan dulu.')
    suggestion = fields.Char('Kandidat Terbaik', readonly=True, copy=False)
    suggested_partner_id = fields.Many2one('res.partner', 'Dugaan Pemilik', readonly=True, copy=False)
    finding = fields.Selection(FINDINGS, 'Temuan', readonly=True, copy=False, index=True)
    finding_note = fields.Char('Uraian Temuan', readonly=True, copy=False)
    analysed_at = fields.Datetime('Dianalisis Pada', readonly=True, copy=False)
    candidate_html = fields.Html('Kandidat', compute='_compute_candidate_html', sanitize=False, groups='account.group_account_readonly')

    partner_id = fields.Many2one('res.partner', 'Pemilik', readonly=True, tracking=True, index=True, copy=False)
    basis = fields.Selection(BASIS, 'Dasar', readonly=True, copy=False)
    basis_note = fields.Char('Bukti', readonly=True, copy=False)
    confirmed_by_id = fields.Many2one('res.users', 'Dikonfirmasi Oleh', readonly=True, copy=False)
    confirmed_at = fields.Datetime('Dikonfirmasi Pada', readonly=True, copy=False)
    reclass_move_id = fields.Many2one('account.move', 'Jurnal Pemindahan', readonly=True, copy=False, groups='account.group_account_readonly')
    bank_return_note = fields.Char('Dikembalikan lewat Bank', readonly=True, copy=False, help='Nomor surat atau tiket dari bank pengirim.')
    dispute_reason = fields.Char('Sebab Sengketa', readonly=True, copy=False)

    asked_user_id = fields.Many2one('res.users', 'Ditanyakan ke', readonly=True, copy=False, index='btree_not_null')
    asked_at = fields.Datetime('Ditanyakan Pada', readonly=True, copy=False)
    ask_note = fields.Char('Pertanyaan', readonly=True, copy=False)
    answer = fields.Selection([('yes', 'Dikenali'), ('no', 'Tidak dikenali')], 'Jawaban', readonly=True, copy=False)
    answer_partner_id = fields.Many2one('res.partner', 'Menurut Penjualan', readonly=True, copy=False)
    answer_note = fields.Char('Keterangan Jawaban', readonly=True, copy=False)
    can_answer = fields.Boolean(compute='_compute_can_answer')

    _line_unique = models.Constraint('unique(statement_line_id)', 'Mutasi ini sudah punya kasus.')

    # ------------------------------------------------------------------ dihitung
    @api.depends('statement_line_id.amount', 'statement_line_id.amount_currency', 'statement_line_id.foreign_currency_id')
    def _compute_amount(self):
        for case in self:
            line = case.statement_line_id
            case.currency_id, case.amount = line._clickerp_currency() if line else False, line._clickerp_amount() if line else 0.0

    def _open_lines(self):
        """Baris jurnal yang uangnya belum sampai ke tujuan akhirnya: penampung, dana belum teridentifikasi, dan titipan."""
        self.ensure_one()
        line, company = self.statement_line_id, self.company_id
        waiting = company.money_unidentified_account_id | company.money_deposit_account_id
        lines = (line.move_id | self.reclass_move_id).line_ids
        suspense = line.move_id.line_ids.filtered(lambda aml: aml.account_id == line.journal_id.suspense_account_id)
        return suspense, lines.filtered(lambda aml: aml.account_id in waiting and aml.balance < 0 and not aml.reconciled)

    @api.depends('work_state', 'partner_id', 'deadline', 'level', 'amount', 'reclass_move_id.line_ids.amount_residual', 'statement_line_id.is_reconciled',
                 'statement_line_id.move_id.line_ids.amount_residual', 'statement_line_id.move_id.line_ids.account_id', 'company_id.money_unidentified_account_id',
                 'company_id.money_deposit_account_id')
    def _compute_state(self):
        today = fields.Date.context_today(self)
        for case in self:
            suspense, waiting = case._open_lines()
            case.open_amount = abs(sum(suspense.mapped('amount_currency')) + sum(waiting.mapped('amount_residual_currency')))
            zero = (case.currency_id or case.company_id.currency_id).is_zero
            if zero(case.open_amount):
                case.state = 'closed'
            elif case.work_state == 'disputed':
                case.state = 'disputed'
            elif case.partner_id:
                case.state = 'identified'
            elif case.deadline and case.deadline < today:
                case.state = 'unresolved'
            elif not zero(case.open_amount - case.amount):
                case.state = 'matching'
            elif case.work_state == 'investigating':
                case.state = 'investigating'
            else:
                case.state = 'candidate' if case.level in ('exact', 'strong', 'possible') else 'new'

    @api.depends('date')
    def _compute_age(self):
        today = fields.Date.context_today(self)
        for case in self:
            days = (today - case.date).days if case.date else 0
            case.age = '1' if days <= 7 else '2' if days <= 30 else '3' if days <= 90 else '4'

    @api.depends_context('uid')
    @api.depends('asked_user_id', 'answer', 'state')
    def _compute_can_answer(self):
        for case in self:
            case.can_answer = case.asked_user_id == self.env.user and not case.answer and case.state != 'closed'

    @api.depends('state')
    def _compute_candidate_html(self):
        labels, colors = dict(LEVELS), {'exact': 'success', 'strong': 'success', 'possible': 'warning', 'weak': 'secondary'}
        for case in self:
            if case.state in ('closed', 'identified') or not case.id or not self.env.user.has_group('account.group_account_readonly'):
                case.candidate_html = False
                continue
            rows = Markup()
            for item in case.statement_line_id._money_candidates()[:5]:
                facts = Markup('<div class="small text-muted">%s</div>') % '; '.join([*item['reasons'], *item['notes']])
                if item['conflicts']:
                    facts += Markup('<div class="small text-danger">%s: %s</div>') % (self.env._('Bertentangan'), '; '.join(item['conflicts']))
                rows += Markup('<tr><td><span class="badge text-bg-%s">%s</span></td><td><b>%s</b> · %s%s</td><td class="text-end text-nowrap">%s</td><td>%s</td></tr>') % (
                    colors[item['level']], labels[item['level']], item['name'], item['partner'].name or '-', facts, formatLang(self.env, item['amount'], currency_obj=item['currency']), item['action'])
            case.candidate_html = Markup('<div class="table-responsive"><table class="table table-sm mb-0"><thead><tr><th>%s</th><th>%s</th><th class="text-end">%s</th><th>%s</th></tr></thead>'
                                         '<tbody>%s</tbody></table></div>') % (self.env._('Kecocokan'), self.env._('Dokumen'), self.env._('Sisa tagihan'), self.env._('Saran'), rows) if rows else False

    # ------------------------------------------------------------------ penjagaan
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Kasus dibuat dari mutasi banknya: buka Rekonsiliasi, lalu klik “Selidiki”.'))
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('clickerp.fund.case') or '/'
        return super().create(vals_list)

    def write(self, vals):
        own = {name for name in vals if name in self._fields and self._fields[name]._module == 'clickerp_money_control'}
        if not self.env.su and own - EDITABLE:
            raise UserError(self.env._('Status, pemilik, dan jawabannya hanya berubah lewat tombolnya.'))
        before = {case.id: (case.user_id, case.deadline) for case in self} if own & EDITABLE and 'work_state' not in own else {}
        result = super().write(vals)
        for case in self.filtered(lambda c: c.id in before and (c.user_id, c.deadline) != before[c.id]):
            user, deadline = before[case.id]
            case._event('assigned', self.env._('%(who)s, tenggat %(when)s', who=case.user_id.name or '-', when=case.deadline.strftime('%d/%m/%Y') if case.deadline else '-'),
                        before={'user_id': user.id, 'deadline': str(deadline or '')}, after={'user_id': case.user_id.id, 'deadline': str(case.deadline or '')})
        return result

    def _event(self, action, summary, **details):
        self.ensure_one()
        return self.env['clickerp.money.event']._record(self, action, summary, **details)

    def _need_finance(self, *states):
        """Hak dan keadaan sebelum tombol dijalankan; barisnya dikunci supaya dua petugas tidak mengerjakan kasus yang sama bersamaan."""
        if not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._('Langkah ini dikerjakan Keuangan.'))
        self.check_access('read')
        try:
            self.sudo().lock_for_update()
        except LockError as error:
            raise UserError(self.env._('Kasus ini sedang dikerjakan orang lain. Muat ulang halamannya, lalu lihat hasilnya.')) from error
        self.invalidate_recordset()
        labels = dict(STATES)
        for case in self:
            if case.state == 'closed' or (states and case.state not in states):
                raise UserError(self.env._('%(name)s berstatus %(state)s, jadi langkah ini tidak berlaku lagi. Muat ulang halamannya.', name=case.name, state=labels[case.state]))

    # ------------------------------------------------------------------ dibuka dan dianalisis
    @api.model
    def _open_for(self, lines):
        """Buat kasus untuk mutasi yang belum punya, lalu cari kandidatnya."""
        cases = self.sudo()
        for line in lines:
            company = line.company_id
            case = self.sudo().with_company(company).create({
                'statement_line_id': line.id, 'user_id': company.sudo().money_user_id.id, 'deadline': fields.Date.context_today(self) + timedelta(days=company.sudo().money_deadline_days)})
            case._event('case_opened', line.sudo()._money_text(), amount=case.amount, currency=case.currency_id.name, date=str(case.date), label=case.label)
            cases |= case
        cases._analyse()
        return cases.with_env(self.env)

    def _analyse(self):
        """Simpan ringkasan kandidat untuk antrean. Rinciannya selalu dihitung ulang saat kasus dibuka."""
        for case in self.sudo():
            line = case.statement_line_id.with_company(case.company_id)
            candidates = line._money_candidates()
            best = candidates[0] if candidates else None
            finding, note = line._money_finding(candidates)
            case.write({'level': best['level'] if best else 'none', 'suggestion': f"{best['name']} · {best['partner'].name or '-'}" if best else False,
                        'suggested_partner_id': best['partner'].id if best else False, 'finding': finding, 'finding_note': note, 'analysed_at': fields.Datetime.now()})

    @api.model
    def _collect_domain(self, company):
        since = fields.Datetime.now() - timedelta(days=company.money_case_days)
        return [('company_id', '=', company.id), ('journal_id.type', '=', 'bank'), ('amount', '>', 0), ('is_reconciled', '=', False), ('fund_case_ids', '=', False), ('create_date', '<=', since)]

    @api.model
    def _cron_collect(self):
        """Tiap pagi: buka kasus untuk uang masuk yang belum cocok, segarkan kandidat, dan hitung ulang tenggat serta umurnya."""
        Line = self.env['account.bank.statement.line']
        # Simpan bertahap hanya saat dijalankan penjadwal; pemanggil lain memegang transaksinya sendiri.
        progress = self.env['ir.cron']._commit_progress if self.env.context.get('cron_id') else lambda *args, **kwargs: True
        companies = self.env['res.company'].sudo().search([])
        waiting = {company: Line.search(self._collect_domain(company), order='date, id') for company in companies}
        alive = self.sudo().search([('state', '!=', 'closed')])
        progress(remaining=sum(map(len, waiting.values())) + len(alive))
        for company, lines in waiting.items():
            for start in range(0, len(lines), BATCH):
                part = lines[start:start + BATCH]
                self._open_for(part)
                if not progress(len(part)):
                    return
        for start in range(0, len(alive), BATCH):
            part = alive[start:start + BATCH]
            part.filtered(lambda case: case.state not in ('identified', 'disputed'))._analyse()
            self.env.add_to_compute(self._fields['state'], part)
            self.env.add_to_compute(self._fields['age'], part)
            part._recompute_recordset(['state', 'open_amount', 'age'])
            if not progress(len(part)):
                return

    def action_collect(self):
        """Tombol di daftar: tidak menunggu besok pagi, dan tidak menunggu masa tenggangnya."""
        if not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._('Langkah ini dikerjakan Keuangan.'))
        domain = [leaf for leaf in self._collect_domain(self.env.company) if leaf[0] != 'create_date']
        lines = self.env['account.bank.statement.line'].search(domain, order='date, id', limit=BATCH)
        cases = self._open_for(lines)
        message = self.env._('%s uang masuk ditambahkan.', len(cases)) if cases else self.env._('Tidak ada uang masuk baru yang belum cocok.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'success', 'message': message, 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def action_refresh(self):
        self._need_finance()
        self._analyse()
        return True

    # ------------------------------------------------------------------ tombol
    def action_investigate(self):
        self._need_finance('new', 'candidate', 'matching', 'unresolved', 'disputed')
        for case in self.sudo():
            disputed, today = case.work_state == 'disputed', fields.Date.context_today(case)
            values = {'work_state': 'investigating', 'user_id': case.user_id.id or self.env.uid}
            if not case.deadline or case.deadline < today:
                values['deadline'] = today + timedelta(days=case.company_id.money_deadline_days)
            case.write(values)
            case._event('dispute_ended' if disputed else 'investigating', case.user_id.name, reason=case.dispute_reason or '')
            case.activity_unlink([TODO])
            case.activity_schedule(TODO, case.deadline, user_id=case.user_id.id, summary=self.env._('Cari pemilik uang masuk %s', case.name))
        return True

    def action_open_matching(self):
        self.ensure_one()
        line = self.statement_line_id
        return {'type': 'ir.actions.client', 'tag': 'clickerp_bank_reconcile.matching', 'name': self.env._('Rekonsiliasi'), 'context': {'journal_id': line.journal_id.id, 'line_id': line.id}}

    def action_match_best(self):
        """Cocokkan kandidat terbaik. Kandidatnya dihitung ulang di dalam kunci, jadi yang dibukukan bukan saran yang sudah basi."""
        self.ensure_one()
        self._need_finance('new', 'candidate', 'investigating', 'unresolved')
        line = self.statement_line_id
        candidates = line._money_candidates()
        best = candidates[0] if candidates else None
        if not best or best['level'] not in ('exact', 'strong') or best['kind'] == 'paid':
            raise UserError(self.env._('Kandidatnya berubah dan tidak lagi cukup kuat. Klik “Buka di Rekonsiliasi” untuk memeriksanya.'))
        combo = best['kind'] == 'combo'
        writeoff = best['deduction'] or ({'keep_credit': True} if best['gap'] > 0 else None)
        line.clickerp_reconcile([{'aml_id': aml.id, 'full': combo} for aml in best['amls']], writeoff)
        self._own(best['partner'], self._basis_of(best) or 'other', '; '.join(best['reasons']))
        self._event('matched', best['name'], level=best['level'], reasons=best['reasons'], amount=self.amount)
        return True

    def _own(self, partner, basis, note):
        self.ensure_one()
        self.sudo().write({'partner_id': partner.id, 'basis': basis, 'basis_note': note, 'confirmed_by_id': self.env.uid, 'confirmed_at': fields.Datetime.now(), 'work_state': 'investigating'})
        self.sudo().activity_unlink([TODO])

    def action_owner(self):
        self._need_finance()
        self.ensure_one()
        if self.partner_id:
            values = {'partner_id': self.partner_id.id, 'basis': self.basis, 'note': self.basis_note}
        elif self.answer == 'yes':
            values = {'partner_id': self.answer_partner_id.id, 'basis': 'sales', 'note': self.answer_note}
        else:
            best = next(iter(self.statement_line_id._money_candidates()), None)
            sure = best and best['level'] in ('exact', 'strong')
            values = {'partner_id': best['partner'].id if sure else False, 'basis': self._basis_of(best) if sure else False}
        if self.finding in ('duplicate', 'paid_invoice'):
            values['treatment'] = 'credit'      # tagihannya sudah lunas atau akan dilunasi uang yang satunya
        return self._wizard('clickerp.fund.owner', self.env._('Konfirmasi Pemilik'), **values)

    def _basis_of(self, candidate):
        return 'reference' if candidate['numbered'] else 'account' if candidate['partner'] in self.statement_line_id._money_senders() else False

    def _wizard(self, model, title, **values):
        wizard = self.env[model].create({'case_id': self.id, **values})
        return {'type': 'ir.actions.act_window', 'name': title, 'res_model': model, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def action_ask(self):
        self._need_finance('new', 'candidate', 'matching', 'investigating', 'unresolved')
        self.ensure_one()
        partner = self.suggested_partner_id
        return self._wizard('clickerp.fund.note', self.env._('Tanyakan ke Penjualan'), kind='ask', user_id=(partner.user_id or partner.commercial_partner_id.user_id).id)

    def action_dispute(self):
        self._need_finance()
        self.ensure_one()
        return self._wizard('clickerp.fund.note', self.env._('Tandai Disengketakan'), kind='dispute')

    def action_return_via_bank(self):
        """Pengirimnya bukan pelanggan: uangnya dikembalikan atas permintaan bank pengirim, bukan ditransfer ke rekening yang disebut seseorang."""
        if not self.env.user.has_group('account.group_account_manager'):
            raise AccessError(self.env._('Pengembalian lewat bank diputuskan Manajer Keuangan.'))
        self._need_finance()
        self.ensure_one()
        if self.partner_id:
            raise guide_error(self.env, self.env._('Uang ini sudah ada pemiliknya. Pengembaliannya lewat Uang Masuk & Pengembalian ▸ Pengajuan Pengembalian.'),
                              'clickerp_money_control.action_refund_request', self.env._('Buka Pengajuan Pengembalian'), operation='read')
        return self._wizard('clickerp.fund.note', self.env._('Kembalikan lewat Bank Pengirim'), kind='bank')

    def action_clear_owner(self):
        self._need_finance('identified')
        self.ensure_one()
        if self._booked():
            raise guide_error(self.env, self.env._('Uangnya sudah dibukukan atas nama %s. Batalkan dulu pencocokannya di Akuntansi ▸ Rekonsiliasi, lalu ulangi.', self.partner_id.name),
                              'clickerp_bank_reconcile.action_clickerp_bank_matching', self.env._('Buka Rekonsiliasi'), operation='read')
        return self._wizard('clickerp.fund.note', self.env._('Batalkan Pemilik'), kind='clear')

    def action_answer(self):
        self.ensure_one()
        if not self.can_answer:
            raise UserError(self.env._('Pertanyaan ini tidak sedang menunggu jawaban Anda.'))
        return self._wizard('clickerp.fund.answer', self.env._('Milik Siapa Uang Ini?'), partner_id=self.suggested_partner_id.id)

    # ------------------------------------------------------------------ pembukuan
    def _booked(self):
        """Sudah ada bagian yang dibukukan atas nama pemiliknya."""
        self.ensure_one()
        suspense, _waiting = self._open_lines()
        zero = (self.currency_id or self.company_id.currency_id).is_zero
        pool = self.company_id.money_unidentified_account_id
        return zero(sum(suspense.mapped('amount_currency'))) and not self.statement_line_id.move_id.line_ids.filtered(lambda aml: aml.account_id == pool and not aml.reconciled)

    def _book(self, account, label):
        """Pindahkan bagian yang belum selesai ke `account`. Dari penampung lewat rekonsiliasi bank; dari akun dana belum teridentifikasi lewat jurnal
        baru bertanggal hari ini, karena bulannya mungkin sudah dikunci."""
        self.ensure_one()
        line, company = self.statement_line_id, self.company_id
        suspense, waiting = self._open_lines()
        if not line._clickerp_currency().is_zero(sum(suspense.mapped('amount_currency'))):
            line.clickerp_reconcile(writeoff={'account_id': account.id, 'label': label})
        parked = waiting.filtered(lambda aml: aml.account_id == company.money_unidentified_account_id)
        if parked and account != company.money_unidentified_account_id:
            journal = self.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', company.id)], limit=1)
            if not journal:
                raise guide_error(self.env, self.env._('Belum ada jurnal umum untuk memindahkan uangnya. Buat satu di Keuangan & Akuntansi ▸ Konfigurasi ▸ Jurnal.'),
                                  'account.action_account_journal_form', self.env._('Buka Jurnal'), {'default_type': 'general'}, operation='create')
            values = lambda acc, partner, sign: {'name': label, 'account_id': acc.id, 'partner_id': partner.id, 'currency_id': parked.currency_id.id,      # noqa: E731
                                                 'amount_currency': -sign * sum(parked.mapped('amount_residual_currency')), 'balance': -sign * sum(parked.mapped('amount_residual'))}
            move = self.env['account.move'].create({'move_type': 'entry', 'journal_id': journal.id, 'date': fields.Date.context_today(self), 'ref': f'{self.name} · {label}', 'line_ids': [
                Command.create(values(parked.account_id, self.env['res.partner'], 1)), Command.create(values(account, self.partner_id, -1))]})
            move.action_post()
            (parked | move.line_ids.filtered(lambda aml: aml.account_id == parked.account_id)).reconcile()
            self.sudo().reclass_move_id = move
        self._event('booked', f'{account.code} {account.name}', account=account.code, partner=self.partner_id.name or '', amount=self.amount)

    def action_park(self):
        """Untuk tutup buku: uangnya pindah dari penampung ke liabilitas, tanpa pemilik. Kasusnya tetap terbuka."""
        self._need_finance()
        for case in self:
            account = case.company_id.sudo().money_unidentified_account_id
            if not account:
                raise guide_error(self.env, self.env._('Akun dana belum teridentifikasi belum dipilih. Isi di Keuangan & Akuntansi ▸ Uang Masuk & Pengembalian ▸ Pengaturan.'),
                                  'clickerp_money_control.action_setup_open', self.env._('Buka Pengaturan'))
            if case.partner_id:
                raise UserError(self.env._('%s sudah ada pemiliknya. Bukukan lewat “Konfirmasi Pemilik”.', case.name))
            suspense, _waiting = case._open_lines()
            if case.currency_id.is_zero(sum(suspense.mapped('amount_currency'))):
                continue
            case.statement_line_id.clickerp_reconcile(writeoff={'account_id': account.id, 'label': self.env._('Dana belum teridentifikasi %s', case.name)})
            case._event('parked', f'{account.code} {account.name}', amount=case.open_amount)
        return True
