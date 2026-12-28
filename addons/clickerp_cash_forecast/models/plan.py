import re
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date, formatLang

EDITOR = 'account.group_account_user'
TASK = ['mail.mail_activity_data_todo']
KINDS = {'receivable': 'Piutang', 'refund': 'Nota kredit', 'transit': 'Dalam perjalanan', 'payable': 'Utang', 'purchase': 'Order pembelian', 'payroll': 'Gaji', 'deposit': 'Setoran gaji', 'tax': 'Pajak',
         'loan': 'Angsuran', 'routine': 'Rutin'}
KEY = re.compile(r'[a-z.]+(,[\w-]+){1,2}')
STEP = {'week': relativedelta(weeks=1), 'month': relativedelta(months=1), 'quarter': relativedelta(months=3), 'year': relativedelta(years=1)}


class CashPlan(models.Model):
    _name = 'clickerp.cash.plan'
    _description = 'Pengaturan Prakiraan Arus Kas'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda self: self.env.company, ondelete='cascade')
    currency_id = fields.Many2one(related='company_id.currency_id')
    weeks = fields.Integer('Jumlah Minggu', default=13, required=True, tracking=True)
    safe_mode = fields.Selection([('payroll', 'Satu kali gaji sebulan'), ('amount', 'Jumlah tertentu')], 'Batas Aman', default='payroll', required=True, tracking=True,
                                 help='Saldo di bawah batas ini ditandai dan diingatkan. Tanpa penggajian di aplikasi, pilih Jumlah tertentu.')
    safe_amount = fields.Monetary('Batas Aman (Jumlah)', tracking=True)
    overdue_days = fields.Integer('Abaikan yang Terlambat Lebih dari (hari)', default=90, required=True, tracking=True, help='Piutang dan order pembelian yang sudah selama ini terlambat hanya dicatat, tidak dihitung.')
    alert_weeks = fields.Integer('Ingatkan Bila Terjadi dalam (minggu)', default=6, required=True, tracking=True,
                                 help='0 = tanpa pengingat. Minggu yang lebih jauh belum memuat penjualan yang akan datang, jadi selalu tampak lebih rendah.')
    user_id = fields.Many2one('res.users', 'Penerima Pengingat', domain="[('share', '=', False), ('company_ids', 'in', company_id)]", tracking=True, help='Kosong = Manajer Keuangan pertama di perusahaan ini.')
    routine_ids = fields.One2many('clickerp.cash.routine', 'plan_id', 'Pengeluaran Rutin')

    _one_per_company = models.Constraint('unique(company_id)', 'Prakiraan arus kas untuk perusahaan ini sudah punya pengaturan.')
    _sane = models.Constraint('CHECK(weeks BETWEEN 4 AND 26 AND overdue_days BETWEEN 0 AND 730 AND alert_weeks BETWEEN 0 AND 26 AND safe_amount >= 0)',
                              'Periksa isinya: jumlah minggu antara 4 dan 26, pengingat paling jauh 26 minggu, dan batas aman tidak boleh negatif.')

    @api.model
    def _get(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().create({'company_id': company.id})

    # ------------------------------------------------------------------ hitungan
    @api.model
    def _picture(self, company, weeks=None):
        """Prakiraan satu perusahaan. Dihitung dengan hak sistem supaya jumlahnya utuh: yang boleh melihatnya diperiksa oleh pemanggil."""
        plan = self._get(company).with_company(company)
        sources = self.env['clickerp.cash.sources'].sudo().with_company(company)
        today = fields.Date.context_today(self)
        weeks = max(1, min(int(weeks or plan.weeks), 26))
        end = today + timedelta(days=7 * weeks - 1)
        items = plan._apply_changes(sources._collect(plan, today, end), today)
        opening = plan._opening(sources)
        rows = [{'start': today + timedelta(days=7 * i), 'end': today + timedelta(days=7 * i + 6), 'in': 0.0, 'out': 0.0, 'careful_in': 0.0} for i in range(weeks)]
        for item in items:
            for field, column in (('date', 'in'), ('careful', 'careful_in')):
                week = (item[field] - today).days // 7
                if field == 'date':
                    item['week'] = week if week < weeks else None
                if item['counted'] and week < weeks:
                    if item['amount'] > 0:
                        rows[week][column] += item['amount']
                    elif field == 'date':
                        rows[week]['out'] -= item['amount']
        limit, rounded = plan._limit(sources, today), company.currency_id.round
        balance = careful = opening
        for row in rows:
            balance += row['in'] - row['out']
            careful += row['careful_in'] - row['out']
            row.update({'in': rounded(row['in']), 'out': rounded(row['out']), 'balance': rounded(balance), 'careful': rounded(careful), 'low': rounded(balance) < limit, 'careful_low': rounded(careful) < limit})
        first = lambda name: next((i for i, row in enumerate(rows) if row[name]), None)
        lowest = min(range(weeks), key=lambda i: rows[i]['balance'])
        return {'today': today, 'opening': rounded(opening), 'limit': limit, 'weeks': rows, 'items': items, 'lowest': rows[lowest]['balance'], 'lowest_week': lowest,
                'low_week': first('low'), 'careful_low_week': first('careful_low')}

    def _opening(self, sources):
        accounts = sources._cash_journals(self.company_id).default_account_id
        return sum(row[0] for row in sources.env['account.move.line']._read_group(
            [('account_id', 'in', accounts.ids), ('parent_state', '=', 'posted'), ('company_id', '=', self.company_id.id)], [], ['balance:sum'])) if accounts else 0.0

    def _money(self, value):
        """Tanpa angka di belakang koma: ini perkiraan."""
        return f'{self.currency_id.symbol} {formatLang(self.env, value, digits=0)}'

    def _limit(self, sources, today):
        amount = self.safe_amount if self.safe_mode == 'amount' else sources._usual_wage(sources._payroll_months(self.company_id, today))
        return self.currency_id.round(amount)

    def _apply_changes(self, items, today):
        changes = {c.key: c for c in self.env['clickerp.cash.change'].sudo().search([('company_id', '=', self.company_id.id)])}
        for item in items:
            change = changes.get(item['key'])
            if not change:
                continue
            item['changed_by'] = change.user_id.name
            if change.date:
                item.update(date=max(change.date, today), careful=max(change.date, today), counted=True, why='')
            else:
                item.update(counted=False, why=self.env._('Dikeluarkan oleh %s', change.user_id.name))
        return items

    # ------------------------------------------------------------------ layar
    @api.model
    def _check_reader(self):
        if not self.env['clickerp.forecast']._sees_cash():
            raise AccessError(self.env._('Prakiraan arus kas hanya untuk bagian Keuangan dan pimpinan.'))

    @api.model
    def _check_editor(self):
        self._check_reader()
        if not self.env.user.has_group(EDITOR):
            raise AccessError(self.env._('Hanya bagian Keuangan yang bisa mengubah prakiraan ini.'))

    @api.model
    def get_page(self):
        self._check_reader()
        company = self.env.company
        plan, picture = self._get(company), self._picture(company)
        day = lambda value: format_date(self.env, value, date_format='d MMM')
        money = plan._money
        # Yang jatuh di luar rentangnya tidak ada barisnya, kecuali yang memang tidak dihitung.
        items = [{**{name: item[name] for name in ('key', 'label', 'partner', 'model', 'res_id', 'counted', 'why', 'changed_by', 'week')}, 'kind': KINDS[item['kind']], 'into': item['amount'] > 0,
                  'amount': money(abs(item['amount'])), 'size': abs(item['amount']), 'due': day(item['due']), 'date': fields.Date.to_string(item['date']), 'date_label': day(item['date'])}
                 for item in picture['items'] if item['week'] is not None or not item['counted']]
        weeks = [{'label': day(row['start']), 'until': day(row['end']), **{name: formatLang(self.env, row[name], digits=0) for name in ('in', 'out', 'balance', 'careful')}, 'low': row['low'], 'careful_low': row['careful_low'],
                  'has_in': bool(row['in']), 'has_out': bool(row['out'])} for row in picture['weeks']]
        low, careful = picture['low_week'], picture['careful_low_week']
        return {'can_edit': self.env.user.has_group(EDITOR), 'can_setup': plan.with_env(self.env).has_access('write'), 'plan_id': plan.id, 'company': company.name, 'symbol': company.currency_id.symbol, 'today': fields.Date.to_string(picture['today']),
                'opening': money(picture['opening']), 'limit': money(picture['limit']) if picture['limit'] else '', 'lowest': money(picture['lowest']), 'lowest_label': weeks[picture['lowest_week']]['label'],
                'low_label': weeks[low]['label'] if low is not None else '', 'careful_label': weeks[careful]['label'] if careful is not None else '',
                'weeks': weeks, 'items': sorted(items, key=lambda i: -i['size']), 'notes': self._page_notes(plan, picture, money)}

    @api.model
    def _page_notes(self, plan, picture, money):
        """Yang sengaja tidak dihitung, supaya pembacanya tahu batas angkanya."""
        company, notes, sudo = plan.company_id, [], self.sudo().env
        orders = sudo['sale.order'].search([('company_id', '=', company.id), ('state', '=', 'sale'), ('invoice_status', 'in', ('no', 'to invoice'))])
        waiting = sum(order.currency_id._convert(order.amount_to_invoice, company.currency_id, company, picture['today']) for order in orders if order.amount_to_invoice > 0)
        if waiting:
            notes.append({'code': 'orders', 'text': self.env._('Pesanan pelanggan yang belum difakturkan: %s. Uangnya belum pasti, jadi tidak dihitung.', money(waiting))})
        loose = sudo['account.bank.statement.line'].search([('company_id', '=', company.id), ('is_reconciled', '=', False)])
        if loose:
            notes.append({'code': 'bank', 'text': self.env._('%(count)s mutasi bank senilai %(amount)s belum dicocokkan. Fakturnya masih tampak belum dibayar, padahal uangnya sudah ada di saldo.',
                                                            count=len(loose), amount=money(sum(abs(line.amount) for line in loose)))})
        if not picture['limit']:
            notes.append({'code': 'limit', 'text': self.env._('Batas amannya belum ada karena belum ada gaji yang disahkan. Isi jumlahnya di Pengaturan.')})
        notes.append({'code': 'future', 'text': self.env._('Penjualan yang belum terjadi tidak ditebak, jadi minggu-minggu terakhir selalu tampak lebih rendah dari kenyataannya.')})
        return notes

    @api.model
    def _change(self, key, date=False):
        self._check_editor()
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise UserError(self.env._('Baris ini tidak dikenal. Muat ulang halamannya.'))
        Change, company = self.env['clickerp.cash.change'].sudo(), self.env.company
        found = Change.search([('company_id', '=', company.id), ('key', '=', key)])
        vals = {'date': date, 'user_id': self.env.uid}
        found.write(vals) if found else Change.create({'company_id': company.id, 'key': key, **vals})
        page = self.get_page()
        if all(item['key'] != key for item in page['items']) and all(item['key'] != key for item in self._picture(company)['items']):
            raise UserError(self.env._('Baris ini sudah tidak ada, mungkin baru saja dibayar. Muat ulang halamannya.'))
        return page

    @api.model
    def shift(self, key, date):
        """Perkiraan tanggal sendiri untuk satu butir. Dokumennya tidak berubah."""
        day = fields.Date.to_date(date)
        if not day or day < fields.Date.context_today(self):
            raise UserError(self.env._('Pilih tanggal hari ini atau sesudahnya.'))
        return self._change(key, day)

    @api.model
    def leave_out(self, key):
        return self._change(key)

    @api.model
    def restore(self, key):
        self._check_editor()
        self.env['clickerp.cash.change'].sudo().search([('company_id', '=', self.env.company.id), ('key', '=', key)]).unlink()
        return self.get_page()

    @api.model
    def open_settings(self):
        self._check_editor()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pengaturan Prakiraan'), 'res_model': self._name, 'res_id': self._get(self.env.company).id, 'views': [[False, 'form']], 'target': 'current'}

    def action_open_forecast(self):
        return self.env['ir.actions.actions']._for_xml_id('clickerp_cash_forecast.action_cash_forecast')

    # ------------------------------------------------------------------ pengingat
    def _receiver(self):
        """Orang yang dipilih, atau Manajer Keuangan pertama. Administrator sistem ditaruh terakhir."""
        self.ensure_one()
        works_here = lambda user: user.active and not user.share and self.company_id in user.company_ids
        if self.user_id and works_here(self.user_id):
            return self.user_id
        people = self.env.ref('account.group_account_manager').sudo().all_user_ids.filtered(works_here)
        return people.sorted(lambda u: (u.has_group('base.group_system'), u.id))[:1]

    def _watch(self):
        """Satu tugas selama saldonya diperkirakan turun di bawah batas aman; hilang sendiri begitu tidak lagi."""
        self.ensure_one()
        picture = self._picture(self.company_id)
        gone = self.env['clickerp.cash.change'].sudo().search([('company_id', '=', self.company_id.id), ('key', 'not in', [item['key'] for item in picture['items']])])
        # Tagihan yang tertutup uang muka atau sedang diperbaiki hilang sementara dari prakiraan; rencana bayarnya tetap berlaku
        gone.filtered(lambda change: not change._planned_lines().filtered(lambda line: not line.reconciled and line.parent_state != 'cancel')).unlink()
        week, task = picture['low_week'], self.activity_search(TASK)
        if week is None or week >= self.alert_weeks:
            task.unlink()
            return
        user, row = self._receiver(), picture['weeks'][week]
        if not user:
            return
        summary = self.env._('Saldo diperkirakan turun ke %(amount)s pada minggu %(week)s, di bawah batas aman %(limit)s', amount=self._money(row['balance']), limit=self._money(picture['limit']),
                             week=format_date(self.env, row['start'], lang_code='id_ID', date_format='d MMMM'))
        vals = {'user_id': user.id, 'summary': summary, 'date_deadline': max(row['start'] - timedelta(days=7), picture['today'])}
        if task:
            task[:1].write(vals)
        else:
            self.activity_schedule(TASK[0], **vals)

    @api.model
    def _cron_watch(self):
        for company in self.env['res.company'].search([]):
            if self.env['clickerp.cash.sources']._cash_journals(company):
                self._get(company).with_context(tz=company.partner_id.tz or 'Asia/Jakarta')._watch()


class CashRoutine(models.Model):
    _name = 'clickerp.cash.routine'
    _description = 'Pengeluaran atau Pemasukan Rutin'
    _order = 'date_next, id'

    plan_id = fields.Many2one('clickerp.cash.plan', required=True, readonly=True, ondelete='cascade', index=True, default=lambda self: self.env['clickerp.cash.plan']._get(self.env.company))
    company_id = fields.Many2one(related='plan_id.company_id', store=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    name = fields.Char('Untuk Apa', required=True, help='Misalnya sewa kantor, THR, atau pajak tahunan.')
    direction = fields.Selection([('out', 'Keluar'), ('in', 'Masuk')], 'Arah', default='out', required=True)
    amount = fields.Monetary('Jumlah', required=True)
    date_next = fields.Date('Tanggal Berikutnya', required=True, default=fields.Date.context_today)
    repeat = fields.Selection([('once', 'Sekali'), ('week', 'Tiap Minggu'), ('month', 'Tiap Bulan'), ('quarter', 'Tiap 3 Bulan'), ('year', 'Tiap Tahun')], 'Berulang', default='month', required=True)
    date_end = fields.Date('Sampai')
    partner_id = fields.Many2one('res.partner', 'Dibayar ke', help='Bila diisi, perkiraannya hilang sendiri begitu tagihannya dicatat, jadi tidak terhitung dua kali.')
    active = fields.Boolean(default=True)

    _positive = models.Constraint('CHECK(amount > 0)', 'Jumlahnya harus lebih dari nol.')

    def _dates(self, start, end):
        """Semua tanggalnya di antara `start` dan `end`. Tanggal 31 di bulan pendek berarti hari terakhirnya, dan kembali ke 31 sesudahnya."""
        self.ensure_one()
        end = min(end, self.date_end) if self.date_end else end
        if self.repeat == 'once':
            return [self.date_next] if start <= self.date_next <= end else []
        days, number = [], 0
        while (day := self.date_next + STEP[self.repeat] * number) <= end:
            if day >= start:
                days.append(day)
            number += 1
        return days


class CashChange(models.Model):
    _name = 'clickerp.cash.change'
    _description = 'Perkiraan Sendiri di Prakiraan Arus Kas'

    company_id = fields.Many2one('res.company', required=True, ondelete='cascade')
    key = fields.Char(required=True)
    date = fields.Date(help='Kosong = tidak dihitung.')
    user_id = fields.Many2one('res.users', required=True)

    _one_per_item = models.Constraint('unique(company_id, key)', 'Baris ini sudah punya perkiraan sendiri.')
