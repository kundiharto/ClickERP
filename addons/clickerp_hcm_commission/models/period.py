from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_date

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_sales_marketing_report.lib.numbers import D

from .engine import CommissionFacts
from .entry import HELD

STAMPS = {'state', 'prepared_by_id', 'approved_by_id', 'approved_at', 'approver_ids', 'computed_at'}


class HcmCommissionPeriod(models.Model):
    _name = 'hcm.commission.period'
    _description = 'Komisi Bulanan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_from desc'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date_from = fields.Date('Bulan', required=True, default=lambda s: fields.Date.context_today(s).replace(day=1) - relativedelta(months=1))
    date_to = fields.Date('Sampai', compute='_compute_date_to', store=True)
    pay_date = fields.Date('Masuk Slip Mulai', compute='_compute_pay_date', store=True, readonly=False, help='Slip gaji pertama yang memuat komisi ini.')
    state = fields.Selection([('draft', 'Dihitung'), ('review', 'Diperiksa'), ('locked', 'Terkunci')], 'Status', default='draft', required=True, readonly=True, copy=False, index=True, tracking=True)
    entry_ids = fields.One2many('hcm.commission.entry', 'period_id', 'Rincian')
    statement_ids = fields.One2many('hcm.commission.statement', 'period_id', 'Per Karyawan', readonly=True)
    total = fields.Monetary('Total Komisi', compute='_compute_total', store=True)
    held_count = fields.Integer('Menunggu Keuangan', compute='_compute_held_count')
    gap_ids = fields.One2many('hcm.commission.gap', 'period_id', 'Belum Berkomisi', readonly=True)
    gap_count = fields.Integer('Faktur Belum Berkomisi', compute='_compute_gap_count')
    unassigned = fields.Text('Belum Terhitung', readonly=True, copy=False)       # keterangan periode yang dihitung sebelum ada `gap_ids`
    computed_at = fields.Datetime('Dihitung Pada', readonly=True, copy=False)
    prepared_by_id = fields.Many2one('res.users', 'Disiapkan Oleh', readonly=True, copy=False)
    approver_ids = fields.Many2many('res.users', 'hcm_commission_period_approver_rel', string='Penyetuju', readonly=True, copy=False)
    approved_by_id = fields.Many2one('res.users', 'Disetujui Oleh', readonly=True, copy=False)
    approved_at = fields.Datetime('Disetujui Pada', readonly=True, copy=False)
    can_approve = fields.Boolean(compute='_compute_can_approve')

    _month = models.Constraint('unique(company_id, date_from)', 'Komisi bulan ini sudah ada.')

    @api.depends('date_from')
    def _compute_date_to(self):
        for period in self:
            period.date_to = period.date_from and period.date_from + relativedelta(day=31)

    @api.depends('date_from')
    def _compute_pay_date(self):        # terpisah: isian dari formulir membuat kerangka melewati semua kolom semetode
        for period in self:
            period.pay_date = period.date_from and period.date_from + relativedelta(months=1, day=1)

    @api.depends('date_from')
    def _compute_display_name(self):
        for period in self:
            period.display_name = self.env._('Komisi %s', format_date(self.env, period.date_from, date_format='MMMM yyyy')) if period.date_from else ''

    @api.depends('statement_ids.payable')
    def _compute_total(self):
        for period in self:
            period.total = sum(period.statement_ids.mapped('payable'))

    @api.depends('entry_ids.cost_status')
    def _compute_held_count(self):
        for period in self:
            period.held_count = len(period.entry_ids.filtered(lambda e: e.cost_status in HELD))

    @api.depends('gap_ids.invoice_count')
    def _compute_gap_count(self):
        for period in self:
            period.gap_count = len(period.sudo().gap_ids.invoice_ids)

    @api.depends_context('uid')
    @api.depends('state', 'prepared_by_id')
    def _compute_can_approve(self):
        for period in self:
            period.can_approve = period.state == 'review' and not period._conflict() and self.env['hcm.policy']._can('approve_commission', period.company_id)

    def _conflict(self):
        """Penyiapnya, dan siapa pun yang menerima komisi bulan itu, tidak memutuskan."""
        period = self.sudo()
        return self.env.user in (period.prepared_by_id | period.statement_ids.employee_id.user_id)

    # ------------------------------------------------------------------ penjagaan
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('date_from'):
                vals['date_from'] = fields.Date.to_date(vals['date_from']).replace(day=1)
            if not self.env.su:
                for name in STAMPS & set(vals):
                    vals.pop(name)
        periods = super().create(vals_list)
        periods.action_compute()
        return periods

    def write(self, vals):
        if not self.env.su and STAMPS & set(vals):
            raise UserError(self.env._('Status komisi berubah lewat tombolnya.'))
        if {'date_from', 'company_id', 'pay_date', 'entry_ids'} & set(vals) and self.filtered(lambda p: p.state != 'draft'):
            raise UserError(self.env._('Periode komisi yang sedang diperiksa atau terkunci tidak bisa diubah.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_draft(self):
        if self.filtered(lambda p: p.state != 'draft'):
            raise UserError(self.env._('Periode komisi yang sudah diperiksa tidak bisa dihapus.'))

    # ------------------------------------------------------------------ menghitung
    @api.model
    def _seller(self, user, company):
        people = user.sudo().with_context(active_test=False).employee_ids.filtered(lambda e: e.company_id == company)
        return (people.filtered('active') or people)[:1]

    def action_compute(self):
        """Boleh diulang. Yang sudah dipastikan Keuangan tidak ditanyakan lagi selama fakturnya sama."""
        self.check_access('write')
        for period in self.sudo():
            if period.state != 'draft':
                raise UserError(self.env._('Tarik dulu periodenya untuk menghitung ulang.'))
            earlier = self.sudo().search([('company_id', '=', period.company_id.id), ('date_from', '<', period.date_from), ('state', '!=', 'locked')], order='date_from', limit=1)
            if earlier:
                raise UserError(self.env._('Selesaikan dulu %s, supaya pembayarannya tidak masuk ke bulan yang salah.', earlier.display_name))
            period._collect()
            period._price()
            period.computed_at = fields.Datetime.now()
        return True

    def _collect(self):
        """Dasar komisi per faktur dan per orang."""
        self.ensure_one()
        Entry, _ = self.env['hcm.commission.entry'], self.env._
        company, policy = self.company_id, self.env['hcm.policy']._for(self.company_id)
        plans = self.env['hcm.commission.plan'].search([('company_id', '=', company.id), ('date_from', '<=', self.date_to)])
        taken = {(e.source_invoice_id.id, e.employee_id.id, e.entry_type) for e in Entry.search([('company_id', '=', company.id), ('period_id', '!=', self.id), ('source_invoice_id', '!=', False)])}
        facts = CommissionFacts(self.env, company, self.date_to, fields.Date.context_today(self))
        start = min(plans.mapped('date_from'), default=self.date_to + timedelta(days=1))
        sold = [inv for inv in facts.sold if inv.paid_date >= start]
        if sold and any(p.basis == 'margin' for p in plans):
            facts.load_margins(min(inv.date for inv in sold))
        splits = {s.invoice_id.id: [(l.employee_id, D(l.percent)) for l in s.line_ids] for s in self.env['hcm.commission.split'].search([('invoice_id', 'in', [inv.id for inv in sold])])}
        sellers = {user.id: self._seller(user, company) for user in self.env['res.users'].browse({inv.user_id for inv in sold if inv.user_id})}
        found, gaps, exempt = {}, defaultdict(list), set(policy.commission_exempt_user_ids.ids)
        for inv in sold:
            seller = sellers.get(inv.user_id)
            people = splits.get(inv.id) or ([(seller, D(100))] if seller else [])
            is_new = (inv.date - facts.first.get(inv.customer, inv.date)).days < policy.commission_new_days
            matched = False
            for employee, percent in people:
                plan = plans._pick(employee, inv.paid_date, is_new)
                if not plan:
                    if inv.id in splits:        # bagiannya tidak dibayar ke siapa pun, jadi harus terlihat
                        reason = 'mismatch' if plans.filtered(lambda p, e=employee: p._names(e)) else 'no_plan'
                        gaps[employee.sudo().user_id.id or False, employee.id, reason].append(inv.id)
                    continue
                matched = True
                share, proven = facts.cash_share(inv)
                value, status = (inv.net, 'available') if plan.basis == 'cash' else facts.margin(inv)
                note = False
                if status == 'unavailable':
                    note = _('Modal barangnya belum diketahui.')
                elif status == 'estimated':
                    note = _('Modalnya masih perkiraan.')
                if not proven and status == 'available':
                    status, note = 'estimated', _('Pembayarannya belum terjurnal, jadi jumlah uangnya belum terbukti.')
                base = company.currency_id.round(float(value * share * percent / 100)) if value is not None else 0.0
                found[inv.id, employee.id, 'earned'] = {'date': inv.paid_date, 'plan_id': plan.id, 'base': base, 'share': float(percent), 'cost_status': status, 'note': note,
                                                        'snapshot': {'plan': plan._snapshot(), 'invoice': {'number': inv.name, 'net': str(inv.net), 'total': str(inv.total), 'cash_share': str(share), 'paid': str(inv.paid_date),
                                                                                                          'value': None if value is None else str(value), 'new_customer': is_new}}}
            if not matched and inv.id not in splits:
                for employee, _percent in people or [(self.env['hr.employee'], 0)]:
                    user = inv.user_id
                    if not user or user not in exempt:
                        reason = ('no_seller' if not user else 'no_employee') if not employee else 'mismatch' if plans.filtered(lambda p, e=employee: p._names(e)) else 'no_plan'
                        gaps[user or False, employee.id, reason].append(inv.id)
        found = {key: vals for key, vals in found.items() if key not in taken}
        self._collect_returns(facts, found, taken)
        mine = {(e.source_invoice_id.id, e.employee_id.id, e.entry_type): e for e in self.entry_ids if e.source_invoice_id}
        Entry.union(*(e for key, e in mine.items() if key not in found)).unlink()
        for (invoice, employee, kind), vals in found.items():
            entry = mine.get((invoice, employee, kind))
            if entry and entry.cost_status == 'confirmed' and vals['cost_status'] in HELD:
                # Yang dipastikan Keuangan adalah dasar menurut bagiannya saat itu. Pembagian yang berubah ikut menyesuaikannya.
                base = self.currency_id.round(entry.confirmed_base * vals['share'] / entry.share) if entry.share else entry.confirmed_base
                vals.update(cost_status='confirmed', base=base, confirmed_base=base)
            if entry:
                entry.write(vals)
            else:
                Entry.create({**vals, 'period_id': self.id, 'source_invoice_id': invoice, 'employee_id': employee, 'entry_type': kind})
        self.gap_ids.unlink()
        self.env['hcm.commission.gap'].create([{'period_id': self.id, 'user_id': user, 'employee_id': employee, 'reason': reason, 'invoice_ids': [(6, 0, ids)]} for (user, employee, reason), ids in gaps.items()])
        self.unassigned = False

    def _collect_returns(self, facts, found, taken):
        """Retur setelah faktur lunas menarik kembali komisinya sebanding nilainya. Faktur yang lunasnya batal menarik semuanya."""
        _, paid = self.env._, self.env['hcm.commission.entry'].search([('company_id', '=', self.company_id.id), ('entry_type', '=', 'earned'), ('period_id.state', '=', 'locked')])
        by_invoice = defaultdict(list)
        for entry in paid:
            by_invoice[entry.source_invoice_id.id].append(entry)
        live = {inv.id for inv in facts.sold}
        for note, origin, value in facts.credit_notes(self.date_to):
            inv = facts.invoice.get(origin)
            if not inv or not inv.net:
                continue
            part = min(value / inv.net, D(1))
            for entry in by_invoice.get(origin, []):
                key = (note.id, entry.employee_id.id, 'clawback')
                if key not in taken and note.id not in (entry.snapshot or {}).get('returns', []):
                    found[key] = {'date': note.date, 'plan_id': entry.plan_id.id, 'share': entry.share, 'cost_status': 'available', 'base': -self.currency_id.round(float(D(entry.base) * part)), 'rate': entry.rate,
                                  'amount': -self.currency_id.round(float(D(entry.amount) * part)), 'note': _('Retur dari %s', entry.invoice_ref), 'snapshot': {**(entry.snapshot or {}), 'origin': entry.id, 'part': str(part)}}
            # retur atas faktur yang komisinya baru dihitung bulan ini langsung mengurangi dasarnya
            for (invoice, employee, kind), vals in list(found.items()):
                if invoice == origin and kind == 'earned' and (note.id, employee, 'clawback') not in taken:
                    vals['base'] = self.currency_id.round(vals['base'] * float(1 - part))
                    vals['snapshot'].setdefault('returns', []).append(note.id)
                    vals['note'] = ' '.join(filter(None, [vals['note'], _('Sudah dikurangi retur %s.', note.name)]))
        for invoice, entries in by_invoice.items():
            if invoice not in live:
                for entry in entries:
                    key = (invoice, entry.employee_id.id, 'adjustment')
                    if key not in taken and entry.amount:
                        found[key] = {'date': self.date_to, 'plan_id': entry.plan_id.id, 'share': entry.share, 'cost_status': 'available', 'base': -entry.base, 'rate': entry.rate, 'amount': -entry.amount,
                                      'note': _('Pembayaran %s batal atau dibuka lagi.', entry.invoice_ref), 'snapshot': {'origin': entry.id}}

    def _employed_share(self, employee):
        """Bagian bulan yang ia jalani, untuk mengecilkan batas tingkat."""
        person = employee.sudo()
        start = max(self.date_from, person.hcm_join_date or person.contract_date_start or self.date_from)
        end = min(self.date_to, person.contract_date_end or person.departure_date or self.date_to)
        return D(max((end - start).days + 1, 0)) / D((self.date_to - self.date_from).days + 1) or D(1)

    def _price(self):
        """Tarif dan jumlah. Tingkat dihitung dari seluruh dasar orang itu sebulan; yang dasarnya belum ada tidak dianggap nol, melainkan ditahan."""
        self.ensure_one()
        groups = defaultdict(list)
        for entry in self.entry_ids.filtered(lambda e: e.entry_type == 'earned').sorted(lambda e: (e.date, e.source_invoice_id.id)):
            if entry.cost_status == 'unavailable':
                entry.write({'amount': 0, 'rate': 0})
            else:
                groups[entry.employee_id, entry.plan_id].append(entry)
        for (employee, plan), entries in groups.items():
            factor = self._employed_share(employee) if plan.prorate else D(1)
            total = sum((D(e.base) for e in entries), Decimal(0))
            whole, running, given = plan._commission(max(total, Decimal(0)), factor), Decimal(0), 0.0
            for index, entry in enumerate(entries):
                running += D(entry.base)
                share = running / total if total > 0 else Decimal(0)
                due = self.currency_id.round(float(whole if index == len(entries) - 1 and total > 0 else whole * share))
                amount = self.currency_id.round(due - given)
                given = due
                entry.write({'amount': amount, 'rate': amount / entry.base * 100 if entry.base else 0.0})
        self._statements()

    def _statements(self):
        Statement = self.env['hcm.commission.statement']
        previous = {}
        for row in Statement.search([('period_id.company_id', '=', self.company_id.id), ('period_id.date_from', '<', self.date_from)], order='date_from desc, id desc'):
            previous.setdefault(row.employee_id, row.carried_out)
        people = self.entry_ids.employee_id | self.env['hr.employee'].union(*(e for e, carried in previous.items() if carried))
        known = {s.employee_id: s for s in self.statement_ids}
        for employee in people:
            sums = {kind: sum(self.entry_ids.filtered(lambda e: e.employee_id == employee and e.entry_type == kind).mapped('amount')) for kind in ('earned', 'clawback', 'adjustment')}
            vals = {**sums, 'carried_in': previous.get(employee, 0.0)}
            if employee in known:
                known[employee].write(vals)
            else:
                Statement.create({**vals, 'period_id': self.id, 'employee_id': employee.id})
        Statement.union(*(s for employee, s in known.items() if employee not in people)).unlink()

    # ------------------------------------------------------------------ memeriksa dan mengunci
    def action_submit(self):
        self.check_access('write')
        for period in self:
            if period.state != 'draft':
                raise UserError(self.env._('Periode ini sudah dikirim.'))
            period.action_compute()
            if period.held_count:
                raise UserError(self.env._('%s komisi masih memakai dasar perkiraan atau belum ada. Minta Manajer Keuangan memastikannya dulu.', period.held_count))
            if not period.statement_ids:
                raise UserError(self.env._('Belum ada komisi bulan ini.'))
            people = self.env['hcm.policy']._for(period.company_id)._holders('approve_commission') - self.env.user - period.sudo().statement_ids.employee_id.user_id
            if not people:
                raise guide_error(self.env, self.env._('Belum ada orang lain yang berhak menyetujui komisi. Atur di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.'),
                                  'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'))
            period.sudo().write({'state': 'review', 'prepared_by_id': self.env.uid, 'approver_ids': [(6, 0, people.ids)]})
            for user in people:
                period.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=self.env._('Periksa %s', period.display_name))
        return True

    def action_withdraw(self):
        for period in self.filtered(lambda p: p.state == 'review'):
            if not (self.env.user.has_group('clickerp_payroll.group_payroll_user') or self.env.user in period.sudo().approver_ids):
                raise UserError(self.env._('Hanya penyiap atau penyetujunya yang bisa menarik.'))
            period.sudo().write({'state': 'draft', 'prepared_by_id': False, 'approver_ids': [(5,)]})
            period.sudo().activity_unlink(['mail.mail_activity_data_todo'])
        return True

    def action_lock(self):
        for period in self:
            period.lock_for_update()
            period.invalidate_recordset(['state'])
            if period.state != 'review':
                raise UserError(self.env._('Periode ini tidak sedang diperiksa.'))
            if not self.env['hcm.policy']._can('approve_commission', period.company_id):
                raise UserError(self.env._('Kebijakan SDM belum memberi Anda hak menyetujui komisi.'))
            if period._conflict():
                raise UserError(self.env._('Penyiap dan penerima komisi tidak bisa menyetujuinya. Minta rekan yang berhak.'))
            period.sudo().statement_ids._to_payroll()
            period.sudo().write({'state': 'locked', 'approved_by_id': self.env.uid, 'approved_at': fields.Datetime.now()})
            period.sudo().activity_unlink(['mail.mail_activity_data_todo'])
        self.env.transaction.invalidate_ormcache()      # penerimanya kini punya “Komisi per Karyawan”
        return True

    @api.model
    def _cron_prepare(self):
        """Komisi bulan lalu tersedia tanpa perlu dibuat, dan ikut berubah sampai dikirim."""
        for company in self.env['hcm.commission.plan'].search([]).company_id:
            if not self.env['hcm.policy']._for(company).commission_auto:
                continue
            month = fields.Date.context_today(self).replace(day=1) - relativedelta(months=1)
            period = self.search([('company_id', '=', company.id), ('date_from', '=', month)])
            blocked = self.search_count([('company_id', '=', company.id), ('date_from', '<', month), ('state', '!=', 'locked')], limit=1)
            if blocked or period and period.state != 'draft':
                continue
            if period:
                period.action_compute()
            else:
                self.create({'company_id': company.id, 'date_from': month})


class HcmCommissionStatement(models.Model):
    _name = 'hcm.commission.statement'
    _description = 'Komisi Karyawan'
    _order = 'date_from desc, employee_id'

    period_id = fields.Many2one('hcm.commission.period', 'Periode', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='period_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date_from = fields.Date(related='period_id.date_from', store=True, string='Bulan')
    period_state = fields.Selection(related='period_id.state', store=True, string='Status Periode')
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, ondelete='restrict')
    earned = fields.Monetary('Komisi')
    clawback = fields.Monetary('Ditarik Kembali')
    adjustment = fields.Monetary('Penyesuaian')
    carried_in = fields.Monetary('Kurang Bulan Lalu')
    payable = fields.Monetary('Dibayar', compute='_compute_payable', store=True)
    carried_out = fields.Monetary('Dibawa ke Bulan Depan', compute='_compute_payable', store=True)
    attachment_id = fields.Many2one('hr.salary.attachment', 'Penyesuaian Slip Gaji', readonly=True, groups='clickerp_payroll.group_payroll_user')
    entry_ids = fields.One2many('hcm.commission.entry', compute='_compute_entry_ids', string='Rincian')

    _one = models.Constraint('unique(period_id, employee_id)', 'Karyawan ini sudah ada di periode tersebut.')

    @api.depends('earned', 'clawback', 'adjustment', 'carried_in')
    def _compute_payable(self):
        """Yang minus tidak memotong gaji pokok: dibawa ke komisi bulan berikutnya."""
        for row in self:
            total = row.earned + row.clawback + row.adjustment + row.carried_in
            row.payable, row.carried_out = max(total, 0.0), min(total, 0.0)

    @api.depends('employee_id', 'date_from')
    def _compute_display_name(self):
        for row in self:
            row.display_name = self.env._('Komisi %(month)s, %(who)s', month=format_date(self.env, row.date_from, date_format='MMMM yyyy') if row.date_from else '', who=row.employee_id.name or '')

    def _compute_entry_ids(self):
        for row in self:
            row.entry_ids = self.env['hcm.commission.entry'].search([('period_id', '=', row.period_id.id), ('employee_id', '=', row.employee_id.id)])

    def _to_payroll(self):
        for row in self.filtered(lambda s: s.payable and not s.attachment_id):
            rule = row.employee_id.version_id.structure_type_id.default_struct_id.rule_ids.filtered(lambda r: r.code == 'COMMISSION' and r.input_usage in ('employee', 'both'))[:1]
            if not rule:
                raise guide_error(self.env, self.env._('Struktur gaji %s belum punya aturan berkode COMMISSION.', row.employee_id.name),
                                  'clickerp_payroll.action_structure', self.env._('Buka Struktur Gaji'), res_id=row.employee_id.version_id.structure_type_id.default_struct_id.id)
            row.attachment_id = self.env['hr.salary.attachment'].create({
                'employee_id': row.employee_id.id, 'company_id': row.company_id.id, 'salary_rule_id': rule.id, 'amount': row.payable, 'date_start': row.period_id.pay_date, 'hcm_statement_id': row.id,
                'description': row.period_id.display_name})


class HrSalaryAttachment(models.Model):
    _inherit = 'hr.salary.attachment'

    hcm_statement_id = fields.Many2one('hcm.commission.statement', 'Komisi', readonly=True, index=True, ondelete='restrict')

    def write(self, vals):
        if not self.env.su and {'amount', 'employee_id', 'salary_rule_id', 'is_recurring', 'hcm_statement_id'} & set(vals) and self.filtered('hcm_statement_id'):
            raise UserError(self.env._('Komisi yang sudah terkunci tidak bisa diubah di sini. Selisihnya dicatat sebagai penyesuaian di periode berikutnya.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_not_commission(self):
        if self.filtered('hcm_statement_id'):
            raise UserError(self.env._('Komisi yang sudah terkunci tidak bisa dihapus dari slip gaji.'))
