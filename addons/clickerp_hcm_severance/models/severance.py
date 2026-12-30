"""Hak Akhir: apa yang diterima karyawan yang berhenti, dari Keluar Kerja sampai menjadi tagihan.

Angkanya terisi sendiri dan bisa dikoreksi selama masih draf. Begitu diajukan semuanya terkunci: perubahan gaji atau aturan sesudahnya tidak mengubah yang sudah
diputuskan. Pajaknya final dan terpisah dari PPh 21 gaji, jadi tidak pernah lewat slip."""
from datetime import timedelta

from dateutil.relativedelta import relativedelta
from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_round
from odoo.tools.misc import format_date, formatLang

from odoo.addons.clickerp_guide.navigation import guide_error

EDITOR = 'clickerp_payroll.group_payroll_manager'
CATEGORY = 'clickerp_hcm_severance.approval_category_severance'
SYSTEM = {'state', 'approval_request_id', 'bill_id', 'self_decided', 'rule_id', 'wage_found', 'wage_note', 'offboarding_id'}


def rounded(value):
    return float_round(value, precision_digits=0)      # rupiah penuh, supaya jumlahnya bisa ditransfer


def plain(value):
    return f'{value:g}'.replace('.', ',')


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    severance_account_id = fields.Many2one('account.account', 'Akun Beban Hak Akhir', domain="[('account_type', 'in', ('expense', 'expense_other', 'expense_direct_cost')), ('company_ids', 'in', company_id)]", tracking=True)
    severance_tax_account_id = fields.Many2one('account.account', 'Akun Utang Pajak Hak Akhir', domain="[('account_type', 'in', ('liability_current', 'liability_payable')), ('company_ids', 'in', company_id)]", tracking=True,
                                               help='Sebaiknya akun tersendiri, supaya tidak tercampur dengan PPh 21 gaji di Rekap Setoran.')
    severance_user_id = fields.Many2one('res.users', 'Penerima Tagihan Hak Akhir', domain="[('share', '=', False)]", tracking=True, help='Kosong = penerima tugas setoran gaji.')


class HcmSeverance(models.Model):
    _name = 'hcm.severance'
    _description = 'Hak Akhir Karyawan'
    _inherit = ['mail.thread', 'clickerp.approval.mixin']
    _order = 'id desc'

    offboarding_id = fields.Many2one('hcm.offboarding', 'Keluar Kerja', required=True, readonly=True, index=True, ondelete='restrict')
    employee_id = fields.Many2one(related='offboarding_id.employee_id', string='Karyawan', store=True, index=True)
    company_id = fields.Many2one(related='offboarding_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    last_day = fields.Date('Hari Terakhir', readonly=True)
    rule_id = fields.Many2one('hcm.severance.rule', 'Aturan', readonly=True, ondelete='restrict')
    kind = fields.Selection([('permanent', 'Karyawan tetap'), ('contract', 'Karyawan kontrak')], 'Jenis', required=True, default='permanent', tracking=True)
    reason_id = fields.Many2one('hcm.severance.reason', 'Alasan Berhenti', domain="[('rule_id', '=', rule_id)]", tracking=True, ondelete='restrict')
    article = fields.Char(related='reason_id.article', string='Pasal')

    # ---- dasar hitungan
    start_date = fields.Date('Mulai Bekerja', tracking=True, help='Karyawan tetap: sejak pertama bergabung. Karyawan kontrak: awal kontrak yang berakhir ini.')
    service_label = fields.Char('Masa Kerja', compute='_compute_service', store=True)
    years = fields.Integer(compute='_compute_service', store=True)
    months = fields.Float(compute='_compute_service', store=True)
    wage = fields.Monetary('Upah Sebulan', tracking=True, help='Gaji pokok dan tunjangan tetap.')
    wage_found = fields.Monetary(readonly=True)
    wage_note = fields.Char(readonly=True)
    day_divisor = fields.Integer('Pembagi Upah Sehari', readonly=True)

    # ---- hak
    severance_amount = fields.Monetary('Uang Pesangon', compute='_compute_rights', store=True)
    severance_basis = fields.Char(compute='_compute_rights', store=True)
    service_amount = fields.Monetary('Uang Penghargaan Masa Kerja', compute='_compute_rights', store=True)
    service_basis = fields.Char(compute='_compute_rights', store=True)
    compensation_amount = fields.Monetary('Uang Kompensasi Kontrak', compute='_compute_rights', store=True)
    compensation_basis = fields.Char(compute='_compute_rights', store=True)
    leave_days = fields.Float('Sisa Cuti (hari)', digits=(6, 1), tracking=True, help='Cuti tahunan yang belum diambil dan belum gugur.')
    leave_amount = fields.Monetary('Penggantian Sisa Cuti', compute='_compute_rights', store=True)
    leave_basis = fields.Char(compute='_compute_rights', store=True)
    travel_amount = fields.Monetary('Ongkos Pulang', tracking=True, help='Ke tempat karyawan dulu diterima bekerja, beserta keluarganya.')
    other_amount = fields.Monetary('Hak Lain', tracking=True)
    other_note = fields.Char('Keterangan Hak Lain')
    parting = fields.Boolean(related='reason_id.parting')
    parting_amount = fields.Monetary('Uang Pisah', compute='_compute_parting', store=True, readonly=False, tracking=True, help='Besarnya mengikuti perjanjian kerja atau peraturan perusahaan.')
    gross = fields.Monetary('Jumlah Hak', compute='_compute_totals', store=True, tracking=True)
    tax = fields.Monetary('Pajak Final', compute='_compute_totals', store=True)
    net = fields.Monetary('Dibayarkan', compute='_compute_totals', store=True)
    warning = fields.Text('Perlu Diperiksa', compute='_compute_warning')
    note = fields.Text('Catatan')

    state = fields.Selection([('draft', 'Draf'), ('waiting', 'Menunggu Persetujuan'), ('approved', 'Disetujui'), ('cancelled', 'Dibatalkan')], 'Status', default='draft', required=True, readonly=True, copy=False,
                             tracking=True, index=True)
    approval_request_id = fields.Many2one('clickerp.approval.request', 'Permintaan Persetujuan', readonly=True, copy=False)
    self_decided = fields.Boolean('Diputuskan Pengajunya Sendiri', readonly=True, copy=False)
    bill_id = fields.Many2one('account.move', 'Tagihan', readonly=True, copy=False, ondelete='restrict')

    _one_open = models.UniqueIndex("(offboarding_id) WHERE state != 'cancelled'", 'Hak akhir untuk proses keluar ini sudah dihitung.')
    _positive = models.Constraint('CHECK(wage >= 0 AND leave_days >= 0 AND travel_amount >= 0 AND other_amount >= 0 AND parting_amount >= 0)', 'Jumlahnya tidak boleh minus.')

    @api.depends('employee_id')
    def _compute_display_name(self):
        for right in self:
            right.display_name = self.env._('Hak Akhir %s', right.sudo().employee_id.name or '')

    # ------------------------------------------------------------------ hitungan
    @api.depends('start_date', 'last_day')
    def _compute_service(self):
        """Hari terakhir ikut dihitung: 1 Juli sampai 30 Juni berarti genap setahun."""
        for right in self:
            if not right.start_date or not right.last_day or right.start_date > right.last_day:
                right.update({'service_label': False, 'years': 0, 'months': 0.0})
                continue
            gap = relativedelta(right.last_day + timedelta(days=1), right.start_date)
            parts = [self.env._('%s tahun', gap.years) if gap.years else '', self.env._('%s bulan', gap.months) if gap.months else '', self.env._('%s hari', gap.days) if gap.days and not gap.years else '']
            right.update({'service_label': ' '.join(filter(None, parts)), 'years': gap.years, 'months': gap.years * 12 + gap.months + gap.days / 30})

    @api.depends('kind', 'reason_id', 'rule_id', 'years', 'months', 'wage', 'leave_days', 'day_divisor')
    def _compute_rights(self):
        _ = self.env._
        for right in self:
            rule, reason, wage = right.rule_id.sudo(), right.reason_id.sudo(), right.wage
            permanent = right.kind == 'permanent'
            severance, service = rule._months('severance', right.years), rule._months('service', right.years)
            article = f", {_('Pasal %s', reason.article)}" if reason.article else ''
            basis = lambda count, factor: _('%(count)s bulan upah × %(factor)s', count=plain(count), factor=plain(factor)) + article
            up, uk = (reason.severance_factor, reason.service_factor) if permanent else (0, 0)
            entitled = not permanent and right.months >= rule.contract_min_months
            right.update({
                'severance_amount': rounded(severance * up * wage), 'severance_basis': basis(severance, up) if up and severance else False,
                'service_amount': rounded(service * uk * wage), 'service_basis': basis(service, uk) if uk and service else False,
                'compensation_amount': rounded(right.months / 12 * wage) if entitled else 0.0,
                'compensation_basis': _('%s bulan ÷ 12 × upah sebulan', plain(round(right.months, 2))) if entitled else False,
                'leave_amount': rounded(right.leave_days * wage / right.day_divisor) if right.day_divisor else 0.0,
                'leave_basis': _('%(days)s hari × upah sebulan ÷ %(divisor)s', days=plain(right.leave_days), divisor=right.day_divisor) if right.leave_days else False})

    @api.depends('reason_id', 'kind')
    def _compute_parting(self):
        for right in self:
            if right.kind != 'permanent' or not right.reason_id.sudo().parting:
                right.parting_amount = 0.0

    @api.depends('severance_amount', 'service_amount', 'compensation_amount', 'leave_amount', 'travel_amount', 'other_amount', 'parting_amount', 'rule_id')
    def _compute_totals(self):
        for right in self:
            rule = right.rule_id.sudo()
            final = right.severance_amount + right.service_amount + right.leave_amount + right.travel_amount + right.other_amount + right.parting_amount
            gross = final + right.compensation_amount
            tax = rounded(rule._tax(gross if rule.contract_taxed else final)) if rule else 0.0
            right.update({'gross': gross, 'tax': tax, 'net': gross - tax})

    @api.depends('wage', 'wage_found', 'kind', 'reason_id', 'parting_amount', 'rule_id', 'start_date', 'compensation_amount', 'leave_days', 'last_day', 'offboarding_id.last_day')
    def _compute_warning(self):
        _ = self.env._
        for right in self:
            rule, notes = right.rule_id.sudo(), []
            if right.offboarding_id.last_day and right.last_day != right.offboarding_id.last_day:
                notes.append(_('Hari terakhirnya sudah diubah menjadi %s. Klik Hitung Ulang.', format_date(self.env, right.offboarding_id.last_day, date_format='dd/MM/yyyy')))
            if not rule.checked_note:
                notes.append(_('Aturan %s belum diperiksa konsultan. Minta diperiksa sebelum dibayarkan.', rule.name or ''))
            if right.wage_note:
                notes.append(right.wage_note)
            if right.wage_found and right.currency_id.compare_amounts(right.wage, right.wage_found):
                notes.append(_('Upah di datanya %s. Tulis alasan perubahannya di Catatan.', right._money(right.wage_found)))
            if not right.start_date:
                notes.append(_('Tanggal mulai bekerja belum ada. Isi supaya masa kerjanya terhitung.'))
            if not right.sudo().employee_id.employee_type_id:
                notes.append(_('Jenis perjanjiannya belum diisi, jadi dianggap karyawan tetap.'))
            if not right.leave_days and not self.env['hcm.policy']._for(right.company_id).sudo().annual_type_id:
                notes.append(_('Sisa cuti belum terbaca karena jenis cuti tahunannya belum dipilih di Kebijakan SDM. Isi sendiri, atau pilih jenisnya lalu klik Hitung Ulang.'))
            if right.compensation_amount and not rule.contract_taxed:
                notes.append(_('Pajak uang kompensasi kontrak tidak dihitung. Tanyakan perlakuannya ke konsultan pajak.'))
            if right.reason_id.sudo().parting and not right.parting_amount:
                notes.append(_('Alasan ini memberi uang pisah. Isi menurut perjanjian kerja atau peraturan perusahaan.'))
            right.warning = '\n'.join(notes) or False

    def _money(self, amount):
        return formatLang(self.env, amount, currency_obj=self.currency_id)

    def _lines(self):
        """[(nama, dasarnya, jumlah)] yang bernilai, untuk persetujuan, tagihan, dan cetakan."""
        self.ensure_one()
        rows = {'severance_amount': 'severance_basis', 'service_amount': 'service_basis', 'compensation_amount': 'compensation_basis', 'leave_amount': 'leave_basis', 'travel_amount': False,
                'other_amount': 'other_note', 'parting_amount': False}
        return [(self._fields[field]._description_string(self.env), basis and self[basis] or '', self[field]) for field, basis in rows.items() if self[field]]

    # ------------------------------------------------------------------ mengisi
    @api.model
    def _from_offboarding(self, leaving):
        """Hitungan yang sudah ada, atau yang baru dengan semua yang bisa diketahui sudah terisi."""
        found = self.sudo().search([('offboarding_id', '=', leaving.id), ('state', '!=', 'cancelled')], limit=1)
        if not found:
            found = self.sudo().create({'offboarding_id': leaving.id, 'last_day': leaving.last_day})
            found._fill()
        return found

    def _fill(self):
        self.ensure_one()
        right, _ = self.sudo().with_company(self.company_id), self.env._
        employee, day = right.employee_id, right.offboarding_id.last_day
        version = employee._get_version(day) or employee.version_id
        kind = version.employee_type_id.hcm_kind or employee.employee_type_id.hcm_kind
        if kind in ('intern', 'freelance'):
            raise UserError(_('%s bukan karyawan tetap atau kontrak, jadi tidak ada hak akhir yang dihitung.', employee.name))
        rule = self.env['hcm.severance.rule']._for(right.company_id, day)
        if not rule:
            raise guide_error(self.env, _('Belum ada Aturan Hak Akhir yang berlaku pada %s. Tambahkan di Payroll ▸ Konfigurasi ▸ Aturan Hak Akhir.', format_date(self.env, day)),
                              'clickerp_hcm_severance.action_severance_rule', _('Buka Aturan Hak Akhir'))
        thr = self.env['hr.thr.policy'].sudo().search([('company_id', '=', right.company_id.id)], limit=1) or self.env['hr.thr.policy'].sudo().new({'company_id': right.company_id.id})
        wage, note = thr._monthly_wage(employee, version, day)
        calendar = version.resource_calendar_id or right.company_id.resource_calendar_id
        workdays = len(set(calendar.attendance_ids.mapped('dayofweek')))
        known = right.offboarding_id.reason_id
        reason = right.reason_id if right.reason_id.rule_id == rule else rule.reason_ids.filtered(lambda r: known and r.departure_reason_id == known)[:1]
        right.write({
            'last_day': day, 'rule_id': rule.id, 'reason_id': reason.id, 'kind': 'contract' if kind == 'pkwt' else 'permanent', 'wage': wage, 'wage_found': wage, 'wage_note': note,
            'start_date': version.contract_date_start if kind == 'pkwt' else employee.hcm_join_date, 'day_divisor': rule.divisor_six if workdays >= 6 else rule.divisor_five,
            'leave_days': right._remaining_leave(employee, day)})

    def _remaining_leave(self, employee, day):
        kind = self.env['hcm.policy']._for(self.company_id).annual_type_id.sudo().with_company(self.company_id)
        if not kind:
            return 0.0
        rows = kind.get_allocation_data(employee, day)[employee]
        left = sum(data['virtual_remaining_leaves'] / (employee.resource_calendar_id.hours_per_day or 8 if data['unit_of_measure'] == 'hour' else 1) for _name, data, _needs, _id in rows)
        return max(left, 0.0)

    def action_recompute(self):
        """Baca ulang data karyawan dan aturannya. Isian tangan selain uang pisah, ongkos pulang, dan hak lain kembali ke datanya."""
        self._check_editor()
        for right in self:
            if right.state != 'draft':
                raise UserError(self.env._('Yang sudah diajukan tidak dihitung ulang.'))
            right._fill()
            right.sudo()._compute_rights()
            right.sudo()._compute_totals()
        return True

    @api.model
    def _check_editor(self):
        if not self.env.su and not self.env.user.has_group(EDITOR):
            raise AccessError(self.env._('Hak akhir hanya dihitung Manajer SDM atau petugas yang mengelola gaji.'))

    def write(self, vals):
        if not self.env.su:
            if SYSTEM & vals.keys():
                raise AccessError(self.env._('Status, aturan, dan tagihannya diisi sistem.'))
            if any(right.state != 'draft' for right in self):
                raise UserError(self.env._('Yang sudah diajukan tidak bisa diubah. Bila ditolak, hitungannya terbuka lagi.'))
        return super().write(vals)

    # ------------------------------------------------------------------ mengajukan
    def action_submit(self):
        self._check_editor()
        self.ensure_one()
        _, right = self.env._, self.sudo()
        policy = self.env['hcm.policy']._for(self.company_id).sudo()
        if self.state != 'draft':
            raise UserError(_('Hitungan ini sudah diajukan.'))
        if self.last_day != self.offboarding_id.last_day:
            raise guide_error(self.env, _('Hari terakhirnya sudah diubah di Keluar Kerja. Klik “Hitung Ulang” dulu.'),
                              'clickerp_hcm.action_offboarding', _('Buka Keluar Kerja'), res_id=self.offboarding_id.id, operation='read')
        if self.kind == 'permanent' and not self.reason_id:
            raise UserError(_('Pilih dulu alasan berhentinya. Pesangonnya bergantung pada alasan itu.'))
        if self.currency_id.compare_amounts(self.gross, 0) <= 0:
            raise UserError(_('Belum ada yang dibayarkan. Periksa upah, masa kerja, dan alasannya.'))
        if not policy.severance_account_id or self.tax and not policy.severance_tax_account_id:
            raise guide_error(self.env, _('Akun beban dan utang pajak hak akhir belum dipilih. Isi sekali di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM, bagian Keluar Kerja.'),
                              'clickerp_hcm.action_policy', _('Buka Kebijakan SDM'))
        right.write({'state': 'waiting', 'self_decided': False})
        self.with_company(self.company_id).action_request_approval()
        request = right._approval_requests()[:1]
        right.approval_request_id = request
        request.write({'reason': right._decision_table()})
        right.self_decided = request.approver_ids.user_id == self.env.user
        if right.self_decided:
            for record in (right, request):
                record.message_post(body=_('%s memutuskan pengajuannya sendiri karena belum ada penyetuju dan tidak punya atasan yang bisa memutuskan.', self.env.user.name))
        return True

    def _decision_table(self):
        """Semua yang perlu dilihat penyetuju, di permintaannya sendiri: ia belum tentu punya hak membuka data gaji."""
        self.ensure_one()
        _ = self.env._
        rows = [(_('Karyawan'), self.employee_id.name), (_('Alasan'), self.reason_id.name or dict(self._fields['kind']._description_selection(self.env))[self.kind]),
                (_('Masa kerja'), _('%(label)s, sampai %(day)s', label=self.service_label, day=format_date(self.env, self.last_day))), (_('Upah sebulan'), self._money(self.wage)),
                *((name, f'{self._money(amount)}\n{text}' if text else self._money(amount)) for name, text, amount in self._lines()),
                (_('Pajak final'), f'− {self._money(self.tax)}'), (_('Dibayarkan'), self._money(self.net))]
        rows += [(_('Perlu diperiksa'), self.warning)] if self.warning else []
        rows += [(_('Catatan'), self.note)] if self.note else []
        return Markup('<table class="table table-sm mb-0"><tbody>%s</tbody></table>') % Markup().join(
            Markup('<tr><th class="pe-3 align-top text-nowrap">%s</th><td style="white-space: pre-line">%s</td></tr>') % row for row in rows)

    # ------------------------------------------------------------------ mesin persetujuan
    def _approval_gate(self):
        """Selalu lewat persetujuan, berapa pun jumlahnya."""
        Gate = self.env['clickerp.approval.gate'].sudo()
        return Gate.new({'category_id': self.env.ref(CATEGORY).id, 'amount_field': 'gross', 'min_amount': 0.0}) if self.state == 'waiting' else Gate

    def _approval_applicable(self):
        return self.state == 'waiting'

    def _approval_parts(self, gate):
        return [(self.gross, self.currency_id)]

    def _approver_rows(self, owner, applicants):
        """Penyetuju kategorinya; bila kosong, atasan pengajunya. Yang tidak punya atasan memutuskan sendiri, dan itu ditandai."""
        self.ensure_one()
        category, company = self.env.ref(CATEGORY).sudo(), self.company_id
        rows = category._approvers_for(owner, applicants, company)
        if not rows:
            decider = category._superiors(owner, company)[:1] or owner
            rows = [{'user_id': decider.id, 'required': True, 'sequence': 0}]
        return rows

    def _clickerp_on_approval(self, request, state):
        right, _ = self.sudo(), self.env._
        if right.state != 'waiting' or request.sudo() != right.approval_request_id:
            return
        if state != 'approved':
            right.state = 'draft'
            right.message_post(body=_('Ditolak: %s. Perbaiki hitungannya, lalu ajukan lagi.', request.refuse_reason or '-'))
            return
        super()._clickerp_on_approval(request, state)
        right._bill()

    # ------------------------------------------------------------------ tagihan
    def _bill(self):
        """Tagihan draf untuk Keuangan: haknya sebagai beban, pajaknya sebagai baris minus ke akun utang pajak."""
        self.ensure_one()
        _, policy, employee = self.env._, self.env['hcm.policy']._for(self.company_id).sudo(), self.employee_id
        partner = employee.work_contact_id
        if not partner:
            raise guide_error(self.env, _('%s belum punya kontak, jadi tagihannya tidak bisa dibuat. Isi kontak kerjanya di data karyawan.', employee.name),
                              'hr.open_view_employee_list_my', _('Buka Data Karyawan'), res_id=employee.id, record=self)
        today = fields.Date.context_today(self)
        line = lambda name, account, amount: Command.create({'name': name, 'account_id': account.id, 'quantity': 1, 'price_unit': amount, 'tax_ids': [Command.clear()]})
        lines = [line(f'{name}, {text}' if text else name, policy.severance_account_id, amount) for name, text, amount in self._lines()]
        if self.tax:
            lines.append(line(_('Pajak final hak akhir'), policy.severance_tax_account_id, -self.tax))
        bill = self.env['account.move'].with_company(self.company_id).create({
            'move_type': 'in_receipt', 'partner_id': partner.id, 'invoice_date': today, 'invoice_date_due': max(self.last_day, today), 'ref': self.display_name, 'hcm_severance_id': self.id, 'invoice_line_ids': lines})
        self.write({'state': 'approved', 'bill_id': bill.id})
        receiver = policy.severance_user_id if policy._can_be_told(policy.severance_user_id) else policy._deposit_receiver()
        if receiver:
            bill.activity_schedule('mail.mail_activity_data_todo', user_id=receiver.id, date_deadline=max(self.last_day, today), summary=_('Periksa lalu bayar %s', self.display_name),
                                   note=_('Tarif pajaknya berlaku bila seluruhnya dibayar dalam dua tahun kalender. Cicilan yang lebih lama dihitung berbeda.') if self.tax else False)
        self.message_post(body=_('Disetujui. Tagihan %s sudah dibuat untuk Keuangan.', self._money(self.net)))

    def action_open_bill(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': self.sudo().bill_id.id, 'views': [[False, 'form']]}

    def action_open_offboarding(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'hcm.offboarding', 'res_id': self.offboarding_id.id, 'views': [[False, 'form']]}

    def _cancel_with_leaving(self):
        """Batal keluar: haknya ikut batal, kecuali tagihannya sudah dibukukan."""
        for right in self.sudo().filtered(lambda r: r.state != 'cancelled'):
            if right.bill_id.state == 'posted':
                raise UserError(self.env._('Hak akhir %s sudah dibukukan. Minta Keuangan membatalkan tagihannya dulu.', right.employee_id.name))
            if right.state == 'waiting':
                right.approval_request_id._supersede(self.env._('Dibatalkan karena karyawannya batal keluar.'))
            if right.bill_id:
                right.bill_id.button_cancel()
            right.state = 'cancelled'


class HcmOffboarding(models.Model):
    _inherit = 'hcm.offboarding'

    severance_ids = fields.One2many('hcm.severance', 'offboarding_id', groups=EDITOR)
    can_see_severance = fields.Boolean(compute='_compute_can_see_severance')
    severance_label = fields.Char('Hak Akhir', compute='_compute_can_see_severance')

    @api.depends_context('uid')
    @api.depends('state')
    def _compute_can_see_severance(self):
        allowed = self.env.user.has_group(EDITOR)
        for record in self:
            right = record.sudo().severance_ids.filtered(lambda r: r.state != 'cancelled')[:1] if allowed else None
            record.can_see_severance = allowed
            record.severance_label = f"{right._money(right.net)}, {dict(right._fields['state']._description_selection(self.env))[right.state].lower()}" if right else False

    def action_severance(self):
        """Buka hitungan hak akhirnya, atau buat bila belum ada."""
        self.ensure_one()
        Severance = self.env['hcm.severance']
        Severance._check_editor()
        self.check_access('read')
        if self.state == 'cancelled':
            raise UserError(self.env._('Proses keluar ini sudah dibatalkan.'))
        right = Severance._from_offboarding(self)
        return {'type': 'ir.actions.act_window', 'name': right.display_name, 'res_model': 'hcm.severance', 'res_id': right.id, 'views': [[False, 'form']], 'target': 'current'}

    def action_cancel(self):
        self._check_hr()
        self.sudo().filtered(lambda r: r.state in ('draft', 'scheduled')).severance_ids._cancel_with_leaving()
        return super().action_cancel()


class AccountMove(models.Model):
    _inherit = 'account.move'

    hcm_severance_id = fields.Many2one('hcm.severance', 'Hak Akhir', readonly=True, copy=False, index='btree_not_null', ondelete='set null', groups=EDITOR)


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def _severances(self):
        """{permintaan: hak akhir} untuk permintaan yang berasal dari Hak Akhir."""
        Severance = self.env['hcm.severance'].sudo()
        return {rec: right for rec in self.sudo() if rec.res_model == 'hcm.severance' and (right := Severance.browse(rec.res_id).exists())}

    def _category_approvers(self):
        right = next(iter(self._severances().values()), None)
        return right._approver_rows(self.request_owner_id, self._applicants()) if right else super()._category_approvers()

    def action_open_linked(self):
        if self._severances() and not self.env['hcm.severance'].has_access('read'):
            raise UserError(self.env._('Semua angkanya sudah tertulis di permintaan ini. Hitungannya sendiri hanya dibuka pengelola gaji.'))
        return super().action_open_linked()

    def action_force_approve(self):
        if self._severances():
            raise UserError(self.env._('Hak akhir tidak bisa disetujui paksa. Penyetujunya memutuskan sendiri.'))
        return super().action_force_approve()

    def action_withdraw(self):
        if any(rec.state == 'refused' for rec in self._severances()):
            raise UserError(self.env._('Penolakannya sudah berlaku. Minta pengajunya memperbaiki Hak Akhir, lalu mengajukannya lagi.'))
        return super().action_withdraw()

    def action_draft(self):
        if self._severances():
            raise guide_error(self.env, self.env._('Ajukan lagi dari Hak Akhir, supaya angkanya diperiksa ulang.'),
                              'clickerp_hcm_severance.action_severance', self.env._('Buka Hak Akhir'), res_id=next(iter(self._severances().values())).id, operation='read')
        return super().action_draft()

    def action_cancel(self):
        rights = self._severances()
        if any(rec.state == 'approved' for rec in rights):
            raise guide_error(self.env, self.env._('Tagihannya sudah dibuat. Bila karyawannya batal keluar, batalkan dari Keluar Kerja.'),
                              'clickerp_hcm.action_offboarding', self.env._('Buka Keluar Kerja'), res_id=next(right.offboarding_id.id for rec, right in rights.items() if rec.state == 'approved'))
        result = super().action_cancel()
        for rec, right in rights.items():
            if right.state == 'waiting' and right.approval_request_id == rec:
                right.state = 'draft'
                right.message_post(body=self.env._('Pengajuannya dibatalkan. Hitungannya bisa diubah lagi.'))
        return result
