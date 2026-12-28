"""Halaman Ringkasan uang masuk dan pengembalian. Hanya membaca.

Setiap angka dihitung dari domain yang sama persis dengan daftar yang dibukanya, memakai hak pengguna sendiri. Mata uang berbeda tidak dijumlahkan."""
from ast import literal_eval
from datetime import datetime, time, timedelta
from statistics import median
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools.date_utils import end_of, start_of, subtract
from odoo.tools.misc import formatLang

from .refund_request import LIVE_STATES, STATES

LINE, CASE, AML, REQUEST = 'account.bank.statement.line', 'clickerp.fund.case', 'account.move.line', 'clickerp.refund.request'
KNOWN = ('identified', 'closed')
PERIODS = [('days30', '30 hari terakhir'), ('month', 'Bulan ini'), ('last_month', 'Bulan lalu'), ('year', 'Tahun ini'), ('all', 'Semua'), ('custom', 'Pilih tanggal')]
WINDOW = 180            # hari ke belakang yang dibaca pola mencurigakan
REPEAT, REPEAT_DAYS = 3, 90
NEAR, NEAR_COUNT = 0.9, 2       # nominal 90–100% dari batas aturan, sedikitnya dua kali


class MoneySummary(models.AbstractModel):
    _name = 'clickerp.money.summary'
    _description = 'Ringkasan Uang Masuk & Pengembalian'

    # ------------------------------------------------------------------ saringan
    @api.model
    def _clean(self, filters):
        """Hanya saringan yang dikenal dan bernilai sah yang dipakai; selebihnya diabaikan."""
        filters, out = filters or {}, {}
        for name in ('company', 'journal', 'partner', 'currency', 'type', 'user'):
            value = filters.get(name)
            if isinstance(value, int) and not isinstance(value, bool) and value > 0 or isinstance(value, str) and value.isdecimal() and len(value) < 10:
                out[name] = int(value)
        if filters.get('state') in dict(STATES):
            out['state'] = filters['state']
        out['period'] = filters.get('period') if filters.get('period') in dict(PERIODS) else 'days30'
        for name in ('date_from', 'date_to'):
            try:
                out[name] = fields.Date.to_date(filters.get(name) or None) or False
            except (ValueError, TypeError):
                out[name] = False
        if out.get('company') not in self.env.companies.ids:
            out.pop('company', None)
        return out

    @api.model
    def _dates(self, filters):
        today = fields.Date.context_today(self)
        if filters['period'] == 'days30':
            return today - timedelta(days=29), today
        if filters['period'] == 'month':
            return start_of(today, 'month'), today
        if filters['period'] == 'last_month':
            last = subtract(start_of(today, 'month'), days=1)
            return start_of(last, 'month'), end_of(last, 'month')
        if filters['period'] == 'year':
            return start_of(today, 'year'), today
        return (filters['date_from'], filters['date_to']) if filters['period'] == 'custom' else (False, False)

    @api.model
    def _between(self, field, dates, moment=False):
        """Rentang tanggal. Untuk kolom waktu, batas harinya mengikuti jam pengguna."""
        domain, zone = [], ZoneInfo(self.env.user.tz or 'Asia/Jakarta')
        edge = lambda day: datetime.combine(day, time.min, tzinfo=zone).astimezone(ZoneInfo('UTC')).replace(tzinfo=None)      # noqa: E731
        if dates[0]:
            domain.append((field, '>=', edge(dates[0]) if moment else dates[0]))
        if dates[1]:
            domain.append((field, '<', edge(dates[1] + timedelta(days=1))) if moment else (field, '<=', dates[1]))
        return Domain(domain)

    @api.model
    def _bases(self, filters):
        """{model: saringan yang berlaku untuk model itu}"""
        dates, companies = self._dates(filters), [filters['company']] if filters.get('company') else self.env.companies.ids
        company = Domain('company_id', 'in', companies)
        currency = Domain('currency_id', '=', filters['currency']) if filters.get('currency') else Domain.TRUE
        journal, partner, user = filters.get('journal'), filters.get('partner'), filters.get('user')
        lines = company & currency & Domain([('journal_id.type', '=', 'bank'), ('amount', '>', 0)]) & self._between('date', dates)
        cases = company & currency & self._between('date', dates)
        credits = company & currency & self._between('date', dates) & Domain(literal_eval(self.env.ref('clickerp_money_control.action_credit').sudo().domain))
        requests = company & currency & Domain('state', '!=', 'draft') & self._between('submitted_at', dates, moment=True)
        if journal:
            lines, cases, credits = (part & Domain('journal_id', '=', journal) for part in (lines, cases, credits))
            requests &= Domain('disbursement_ids.journal_id', '=', journal) | Domain('source_move_id.statement_line_id.journal_id', '=', journal)
        if partner:
            lines &= Domain('partner_id', 'child_of', partner) | Domain('fund_case_ids.partner_id', 'child_of', partner)
            cases &= Domain('partner_id', 'child_of', partner)
            credits &= Domain('partner_id', 'child_of', partner)
            requests &= Domain('partner_id', 'child_of', partner)
        if user:
            lines &= Domain('fund_case_ids.user_id', '=', user)
            cases &= Domain('user_id', '=', user)
            requests &= Domain('user_id', '=', user)
        if filters.get('type'):
            requests &= Domain('type_id', '=', filters['type'])
        if filters.get('state'):
            requests &= Domain('state', '=', filters['state'])
        return {LINE: lines, CASE: cases, AML: credits, REQUEST: requests}

    # ------------------------------------------------------------------ angka
    @api.model
    def _specs(self):
        """[(bagian, [(kode, judul, keterangan, model, syarat, kolom nominal, warna)])]"""
        _, today = self.env._, fields.Date.context_today(self)
        unknown = Domain('fund_case_ids.state', 'not in', KNOWN) & Domain('fund_case_ids', '!=', False) | Domain([('fund_case_ids', '=', False), ('is_reconciled', '=', False)])
        known = Domain('fund_case_ids.state', 'in', KNOWN) | Domain([('fund_case_ids', '=', False), ('is_reconciled', '=', True)])
        live, late = Domain('state', 'in', LIVE_STATES), Domain('due_date', '<', today)
        return [
            (_('Uang masuk'), [
                ('incoming', _('Dana masuk'), _('Semua uang masuk di rekening bank'), LINE, Domain.TRUE, 'amount', 'info'),
                ('known', _('Sudah jelas'), _('Cocok dengan dokumennya, atau pemiliknya dikonfirmasi'), LINE, known, 'amount', 'success'),
                ('unknown', _('Belum dikenal'), _('Belum cocok dan belum ada pemiliknya'), LINE, unknown, 'amount', 'warning'),
                ('credits', _('Kelebihan bayar'), _('Uang pelanggan yang belum dipakai'), AML, Domain.TRUE, 'amount_residual_currency', 'info'),
                ('open_cases', _('Penyelidikan terbuka'), _('Kasus yang belum selesai'), CASE, Domain('state', '!=', 'closed'), 'open_amount', 'info'),
                ('late_cases', _('Penyelidikan lewat tenggat'), _('Belum ada pemiliknya dan tenggatnya lewat'), CASE, Domain('state', 'not in', KNOWN) & Domain('deadline', '<', today), 'open_amount', 'danger')]),
            (_('Pengembalian dana'), [
                ('requests', _('Pengajuan'), _('Nominal yang diminta pelanggan'), REQUEST, Domain.TRUE, 'requested_amount', 'info'),
                ('approved', _('Disetujui'), _('Termasuk yang sedang dan sudah dibayar'), REQUEST, Domain('state', 'in', ('approved', 'paying', 'paid')), 'approved_amount', 'success'),
                ('paid', _('Dicairkan'), _('Sudah dibayar kepada pelanggan'), REQUEST, Domain('state', '=', 'paid'), 'approved_amount', 'success'),
                ('unmatched', _('Belum cocok dengan bank'), _('Sudah dibayar, mutasinya belum ada atau berbeda'), REQUEST, Domain('outcome', 'in', ('waiting', 'mismatch')), 'approved_amount', 'warning'),
                ('late', _('Lewat tenggat'), _('Belum dibayar dan tenggatnya lewat'), REQUEST, live & late, 'approved_amount', 'danger'),
                ('risky', _('Risiko tinggi'), _('Masih berjalan dan perlu pemeriksaan lebih'), REQUEST, live & Domain('risk', '=', 'high'), 'approved_amount', 'danger')])]

    @api.model
    def _window(self, title, model, domain):
        views = {LINE: False, AML: self.env.ref('clickerp_money_control.view_credit_list').id, CASE: False, REQUEST: False}
        mode = 'list' if model in (LINE, AML) else 'list,form'
        return {'type': 'ir.actions.act_window', 'name': title, 'res_model': model, 'view_mode': mode, 'views': [[views[model] if kind == 'list' else False, kind] for kind in mode.split(',')],
                'domain': list(domain), 'context': {'create': False}, 'target': 'current'}

    @api.model
    def _card(self, code, title, note, model, domain, field, tone):
        Model = self.env[model]
        groups = Model._read_group(domain, ['currency_id'], ['__count', f'{field}:sum'])
        amounts = [{'currency': currency.id, 'amount': abs(total), 'text': formatLang(self.env, abs(total), currency_obj=currency)} for currency, _count, total in groups if currency and total]
        return {'code': code, 'title': title, 'note': note, 'tone': tone, 'field': field, 'currency_field': 'currency_id', 'count': sum(count for _currency, count, _total in groups),
                'amounts': sorted(amounts, key=lambda row: (row['currency'] != self.env.company.currency_id.id, row['text'])), 'action': self._window(title, model, domain)}

    # ------------------------------------------------------------------ pola
    @api.model
    def _sees_patterns(self):
        """Polanya bisa menyebut orang yang mengerjakan pengajuannya, jadi tidak tampil bagi mereka. Paket peran menambahkan pimpinan."""
        return self.env.user.has_group('account.group_account_manager')

    @api.model
    def _patterns(self, base):
        """Pola yang layak ditanyakan, bukan tuduhan. Aturannya tertulis di sini, dan setiap baris menyebut dasarnya."""
        _, Request, since = self.env._, self.env[REQUEST], fields.Datetime.now() - timedelta(days=WINDOW)
        found = Request.search(base & Domain('submitted_at', '>=', since) & Domain('state', '!=', 'cancelled'), order='submitted_at desc', limit=5000)
        rows = []

        def add(code, title, reason, requests):
            if requests:
                rows.append({'code': code, 'title': title, 'reason': reason, 'count': len(requests), 'action': self._window(title, REQUEST, Domain('id', 'in', requests.ids))})

        shared = [group for print_, group in found.sudo().grouped('dest_print').items() if print_ and len(group.partner_id) > 1]
        add('shared_account', _('Satu rekening untuk beberapa pelanggan'), _('%s rekening tujuan dipakai pelanggan yang berbeda.', len(shared)), Request.union(shared).with_env(self.env))
        add('employee_account', _('Rekening milik karyawan'), _('Rekening tujuannya tercatat di data karyawan.'), found.filtered('employee_account'))
        recent = fields.Datetime.now() - timedelta(days=REPEAT_DAYS)
        repeated = [group for group in found.filtered(lambda r: r.submitted_at >= recent).grouped('partner_id').values() if len(group) >= REPEAT]
        names = ', '.join(group.partner_id.name for group in repeated[:3]) + (' …' if len(repeated) > 3 else '')
        add('repeated', _('Pengembalian berulang'), _('%(count)s pengajuan atau lebih dalam %(days)s hari: %(names)s.', count=REPEAT, days=REPEAT_DAYS, names=names), Request.union(repeated))
        limits = self.env['clickerp.refund.rule'].sudo().search([('extra', '=', False), ('max_amount', '>', 0), ('company_id', 'in', [False, *self.env.companies.ids])])
        near = found.filtered(lambda r: any(NEAR * rule.max_amount <= r._company_amount() <= rule.max_amount for rule in limits if rule.company_id in (rule.company_id.browse(), r.company_id)))
        close = [group for group in [*near.grouped('partner_id').values(), *near.filtered('staff_id').grouped('staff_id').values()] if len(group) >= NEAR_COUNT]
        add('below_limit', _('Nominal tepat di bawah batas persetujuan'), _('Beberapa pengajuan dari pelanggan atau petugas yang sama sedikit di bawah batas yang butuh penyetuju lebih tinggi.'), Request.union(close))
        return rows

    # ------------------------------------------------------------------ halaman
    @api.model
    def get_page(self, filters=None):
        if not self.env.user.has_group('account.group_account_readonly'):
            raise AccessError(self.env._('Ringkasan ini untuk Keuangan dan pimpinan.'))
        filters = self._clean(filters)
        bases, Request = self._bases(filters), self.env[REQUEST]
        sections = [{'title': title, 'cards': [self._card(code, label, note, model, bases[model] & domain, field, tone) for code, label, note, model, domain, field, tone in specs]}
                    for title, specs in self._specs()]
        causes = [{'label': kind.name, 'count': count, 'action': self._window(kind.name, REQUEST, bases[REQUEST] & Domain('type_id', '=', kind.id))}
                  for kind, count in Request._read_group(bases[REQUEST], ['type_id'], ['__count'], order='__count DESC')]
        paid = Request.search_fetch(bases[REQUEST] & Domain('state', '=', 'paid') & Domain('paid_at', '!=', False), ['submitted_at', 'paid_at'], limit=2000)
        days = [(request.paid_at - request.submitted_at).total_seconds() / 86400 for request in paid]
        dates, sees = self._dates(filters), self._sees_patterns()
        label = ' – '.join(day.strftime('%d/%m/%Y') for day in dates if day) or self.env._('Semua tanggal')
        return {'filters': {**filters, 'date_from': str(filters['date_from'] or ''), 'date_to': str(filters['date_to'] or '')}, 'period_label': label, 'options': self._options(filters), 'sections': sections,
                'causes': causes, 'speed': {'count': len(days), 'days': round(median(days), 1) if days else 0}, 'sees_patterns': sees, 'patterns': self._patterns(bases[REQUEST]) if sees else []}

    @api.model
    def _options(self, filters):
        company = Domain('company_id', 'in', [filters['company']] if filters.get('company') else self.env.companies.ids)
        pairs = lambda records: [[record.id, record.display_name] for record in records]      # noqa: E731
        users = {user for model in (CASE, REQUEST) for (user,) in self.env[model]._read_group(company & Domain('user_id', '!=', False), ['user_id'], [])}
        currencies = {currency for (currency,) in self.env[LINE]._read_group(company, ['currency_id'], []) if currency}
        partner = self.env['res.partner'].browse(filters.get('partner') or []).exists()
        return {
            'periods': [list(row) for row in PERIODS], 'companies': pairs(self.env.companies) if len(self.env.companies) > 1 else [], 'partner': [partner.id, partner.display_name] if partner and partner.has_access('read') else False,
            'journals': pairs(self.env['account.journal'].search(company & Domain('type', '=', 'bank'))), 'currencies': sorted(([c.id, c.name] for c in currencies), key=lambda row: row[1]),
            'types': pairs(self.env['clickerp.refund.type'].with_context(active_test=False).search([])), 'states': [list(row) for row in STATES if row[0] != 'draft'],
            'users': sorted(([user.id, user.name] for user in users), key=lambda row: row[1])}

    @api.model
    def create(self, vals_list):
        raise UserError(self.env._('Halaman ini hanya untuk dibaca.'))


class RefundRequest(models.Model):
    _inherit = 'clickerp.refund.request'

    due_date = fields.Date('Tenggat', readonly=True, index=True, help='Dihitung saat pengajuannya masuk, dari Pengaturan. Mengubah pengaturannya tidak menggeser tenggat yang sudah ada.')
    late_level = fields.Integer(readonly=True)
    employee_account = fields.Boolean('Rekening Karyawan', readonly=True)

    def _company_amount(self):
        self.ensure_one()
        request = self.sudo()
        return request.currency_id._convert(request.approved_amount or request.requested_amount, request.company_id.currency_id, request.company_id, fields.Date.context_today(self))

    def _enter(self):
        problem, request = super()._enter(), self.sudo()
        if not problem and request.company_id.money_refund_days:
            request.due_date = fields.Date.context_today(self) + timedelta(days=request.company_id.money_refund_days)
        return problem

    def _assess(self):
        super()._assess()
        for request in self.sudo():
            owned = bool(request.dest_sealed and self._employee_of(request._account_number()))
            if request.employee_account != owned:
                request.employee_account = owned

    @api.model
    def _cron_watch(self):
        """Lewat tenggat: penanggung jawabnya diingatkan sekali, lalu atasannya bila setengah tenggat lagi berlalu tanpa selesai."""
        super()._cron_watch()
        today, _ = fields.Date.context_today(self), self.env._
        for request in self.sudo().search([('state', 'in', LIVE_STATES), ('due_date', '<', today), ('late_level', '<', 2)]):
            overdue = (today - request.due_date).days
            grace = max(request.company_id.money_refund_days // 2, 1)
            user = request.user_id or request.company_id.money_user_id
            level = 2 if overdue > grace and request.late_level else 1
            if level <= request.late_level:
                continue
            if level == 2:
                user = self.env['clickerp.approval.category']._superiors(user, request.company_id)[:1] if user else user
            if user:
                request.activity_schedule('mail.mail_activity_data_todo', today, user_id=user.id, summary=_('%(name)s lewat tenggat %(days)s hari', name=request.name, days=overdue))
            request.late_level = level
            request._event('refund_late', _('%(days)s hari lewat tenggat, dikabarkan ke %(who)s', days=overdue, who=user.name if user else '-'))
