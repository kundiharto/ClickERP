"""Penemu kejanggalan gaji. Hanya menunjuk dan menjelaskan; angkanya tidak pernah diubah sendiri."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_date
from odoo.tools.misc import formatLang


class HcmPayrollFinding(models.Model):
    _name = 'hcm.payroll.finding'
    _description = 'Kejanggalan Gaji'
    _order = 'state, severity, id desc'

    key = fields.Char(required=True, readonly=True, index=True)
    payslip_id = fields.Many2one('hr.payslip', 'Slip Gaji', required=True, readonly=True, index=True, ondelete='cascade')
    payslip_run_id = fields.Many2one('hr.payslip.run', 'Pay Run', related='payslip_id.payslip_run_id', store=True, index=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', related='payslip_id.employee_id', store=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', related='payslip_id.company_id', store=True, index=True)
    code = fields.Char('Kode', required=True, readonly=True, index=True)
    severity = fields.Selection([('block', 'Menghalangi'), ('warn', 'Perlu Penjelasan')], 'Tingkat', required=True, readonly=True)
    evidence = fields.Char('Yang Ditemukan', required=True, readonly=True)
    source = fields.Char('Sumber', readonly=True)
    impact = fields.Char('Akibatnya', readonly=True)
    advice = fields.Char('Yang Dilakukan', readonly=True)
    res_model = fields.Char(readonly=True)
    res_id = fields.Many2oneReference(model_field='res_model', readonly=True)
    state = fields.Selection([('open', 'Terbuka'), ('accepted', 'Diterima'), ('resolved', 'Beres')], 'Status', default='open', required=True, readonly=True, index=True)
    reason = fields.Char('Penjelasan', help='Wajib diisi sebelum diterima. Ikut tersimpan di potret gaji.')
    decided_by_id = fields.Many2one('res.users', 'Diterima Oleh', readonly=True)

    _key_unique = models.Constraint('unique(key)', 'Kejanggalan ini sudah tercatat.')

    @api.depends('employee_id', 'evidence')
    def _compute_display_name(self):
        for row in self:
            row.display_name = f'{row.employee_id.name or ""}: {row.evidence or ""}'

    def write(self, vals):
        if not self.env.su:
            if set(vals) - {'reason'}:
                raise UserError(self.env._('Yang bisa diisi hanya penjelasannya.'))
            if self.filtered(lambda f: f.state != 'open'):
                raise UserError(self.env._('Penjelasan yang sudah diterima tidak bisa diubah. Buka lagi dulu.'))
        return super().write(vals)

    def action_accept(self):
        self.check_access('write')
        for row in self.filtered(lambda f: f.state == 'open'):
            if row.severity == 'block':
                raise UserError(self.env._('“%s” harus dibetulkan, tidak bisa diterima dengan penjelasan.', row.evidence))
            if not (row.reason or '').strip():
                raise UserError(self.env._('Tulis dulu penjelasannya.'))
            row.sudo().write({'state': 'accepted', 'decided_by_id': self.env.uid})
        return True

    def action_reopen(self):
        self.check_access('write')
        if self.payslip_id.sudo().filtered('locked_by_id'):
            raise UserError(self.env._('Slipnya sudah dikunci.'))
        self.filtered(lambda f: f.state == 'accepted').sudo().write({'state': 'open', 'decided_by_id': False})
        return True

    def action_open_source(self):
        self.ensure_one()
        model, res_id = (self.res_model, self.res_id) if self.res_model in self.env and self.res_id else ('hr.payslip', self.payslip_id.id)
        return {'type': 'ir.actions.act_window', 'res_model': model, 'res_id': res_id, 'view_mode': 'form', 'name': self.source or self.env._('Slip Gaji')}

    # ------------------------------------------------------------------ mengikuti data
    @api.model
    def _sync(self, slips):
        """Boleh diulang. Yang sudah dijelaskan tidak ditanyakan lagi selama buktinya sama; yang hilang ditandai beres."""
        slips = slips.sudo().filtered(lambda s: s.state == 'draft')
        found = {}
        for slip in slips:
            for row in self.sudo().with_company(slip.company_id)._scan(slip):
                key = f"{row['code']}:{slip.id}:{row.pop('ref', '')}"
                found[key] = {'res_model': False, 'res_id': False, 'source': False, **row, 'payslip_id': slip.id}
        known = {f.key: f for f in self.sudo().search([('payslip_id', 'in', slips.ids)])}
        self.sudo().create([{**vals, 'key': key} for key, vals in found.items() if key not in known])
        for key, vals in found.items():
            if (row := known.get(key)) and (row.state == 'resolved' or row.evidence != vals['evidence'] or row.severity != vals['severity']):
                row.write({**vals, 'state': 'open', 'decided_by_id': False, 'reason': False})
        self.sudo().union(*(row for key, row in known.items() if key not in found and row.state != 'resolved')).write({'state': 'resolved'})
        return True

    @api.model
    def _scan(self, slip):
        """Daftar kejanggalan satu slip. Modul lain menambah lewat super()."""
        if slip.refund_of_id:       # pembalik adalah cermin slip lama, bukan hitungan baru
            return []
        _, out, person, policy = self.env._, [], slip.employee_id, self.env['hcm.policy']._for(slip.company_id)
        money = lambda value: formatLang(self.env, value, currency_obj=slip.currency_id)

        def add(code, severity, evidence, impact, advice, source=False, record=None, ref=''):
            out.append({'code': code, 'severity': severity, 'evidence': evidence, 'impact': impact, 'advice': advice, 'source': source, 'ref': ref,
                        'res_model': record._name if record else False, 'res_id': record.id if record else False})

        # susunan data
        if person.company_id and person.company_id != slip.company_id or slip.version_id.company_id and slip.version_id.company_id != slip.company_id:
            add('company', 'block', _('Karyawan atau kontraknya milik perusahaan lain.'), _('Gaji dan jurnalnya tercatat di perusahaan yang salah.'), _('Buat slipnya di perusahaan pemilik kontrak.'), _('Data karyawan'), person)
        if not slip.struct_id:
            add('structure', 'block', _('Belum punya struktur gaji.'), _('Gajinya tidak bisa dihitung.'), _('Isi Kategori Gaji di kontraknya.'), _('Kontrak'), person)
        twins = slip.search([('employee_id', '=', person.id), ('id', '!=', slip.id), ('struct_id', '=', slip.struct_id.id), ('state', '!=', 'cancel'), ('refund_of_id', '=', False),
                             ('date_from', '<=', slip.date_to), ('date_to', '>=', slip.date_from)])
        twins = twins.filtered(lambda t: not slip.search_count([('refund_of_id', '=', t.id), ('state', '!=', 'cancel')], limit=1))
        planned = slip.payslip_run_id.extra_reason
        if twins and planned:       # sengaja dibuat, dan alasannya sudah ditulis saat pay run-nya dimulai
            add('duplicate', 'warn', _('Slip tambahan untuk periode yang sama dengan %(slip)s: %(why)s.', slip=twins[0].display_name, why=planned), _('Gajinya terbayar dua kali bila ini keliru.'),
                _('Pastikan memang harus dibayar terpisah.'), _('Slip lain'), twins[0])
        elif twins and not all(twin.payslip_run_id.extra_reason for twin in twins):
            add('duplicate', 'block', _('Ada slip lain untuk periode yang sama: %s.', twins[0].display_name), _('Gajinya bisa terbayar dua kali.'), _('Batalkan salah satunya.'), _('Slip lain'), twins[0])
        if not slip.version_id.sudo()._get_contract_wage():
            add('wage_empty', 'warn', _('Gaji pokoknya nol.'), _('Yang dibayar hanya tunjangan atau komisinya.'), _('Isi gajinya lewat Lengkapi di data karyawannya, lalu hitung ulang slipnya.'), _('Data karyawan'), person)
        if slip.line_ids and slip.net_wage < 0:
            add('negative', 'block', _('Gaji bersihnya minus: %s.', money(slip.net_wage)), _('Tidak bisa ditransfer.'), _('Kurangi potongannya, atau pindahkan sebagian ke bulan depan.'), _('Slip gaji'), slip)

        # tarif
        used = {row['value_id'] for line in slip.line_ids for row in (line.trace or {}).get('parameters', [])}
        for value in self.env['hr.rule.parameter.value'].browse(sorted(used)).exists().filtered(lambda v: not v.is_verified):
            add('unverified', 'block' if policy.verify_rule == 'block' else 'warn', _('Tarif “%s” belum diperiksa.', value.display_name), _('Pajak atau iuran bisa keliru untuk semua orang.'),
                _('Cocokkan dengan sumber resminya, lalu tandai sudah diperiksa.'), _('Tarif dan parameter'), value.rule_parameter_id, ref=value.id)

        # perubahan yang mencolok
        before = slip._previous_slip()
        if before and before.net_wage and slip.line_ids and policy.thp_change_percent:
            change = (slip.net_wage - before.net_wage) / abs(before.net_wage) * 100
            if abs(change) > policy.thp_change_percent:
                add('thp', 'warn', _('Gaji bersih %(way)s %(percent)s%%: dari %(old)s menjadi %(new)s.', way=_('naik') if change > 0 else _('turun'), percent=f'{abs(change):.0f}', old=money(before.net_wage), new=money(slip.net_wage)),
                    _('Bisa salah hitung, bisa juga memang berubah.'), _('Baca penjelasan di slipnya, lalu tulis sebabnya.'), _('Slip sebelumnya'), slip)

        # rekening
        changes = self.env['hcm.bank.change'].search([('employee_id', '=', person.id), ('state', 'in', ['pending_verification', 'approved'])], order='id desc')
        if pending := changes.filtered(lambda c: c.state == 'pending_verification')[:1]:
            add('bank_pending', 'warn', _('Perubahan rekening masih menunggu diperiksa.'), _('Gaji akan masuk ke rekening lama.'), _('Putuskan pengajuan rekeningnya sebelum gajian.'), _('Perubahan rekening'), pending)
        recent = changes.filtered(lambda c: c.state == 'approved' and c.decided_date and c.decided_date >= fields.Datetime.now() - timedelta(days=policy.bank_change_days))[:1]
        if recent and policy.bank_change_days:
            add('bank_recent', 'warn', _('Rekening gajinya baru diganti %s.', format_date(self.env, recent.decided_date)), _('Bila pengajuannya palsu, gajinya hilang.'), _('Pastikan lagi ke orangnya lewat nomor yang sudah dikenal.'),
                _('Perubahan rekening'), recent, ref=recent.id)
        if not person.primary_bank_account_id:
            add('bank_empty', 'warn', _('Belum punya rekening gaji.'), _('Tidak ikut di berkas transfer.'), _('Isi rekeningnya, atau bayar tunai.'), _('Data karyawan'), person)

        # kehadiran dan cuti
        edge = [('employee_id', '=', person.id), ('check_in', '>=', slip.date_from), ('check_in', '<', slip.date_to + timedelta(days=1))]
        Attendance, Leave = self.env['hr.attendance'], self.env['hr.leave']
        overlap = [('employee_id', '=', person.id), ('request_date_from', '<=', slip.date_to), ('request_date_to', '>=', slip.date_from)]
        if not Attendance.search_count(edge, limit=1) and not Leave.search_count([*overlap, ('state', '=', 'validate')], limit=1):
            crew = Attendance.search_count([('employee_id.company_id', '=', slip.company_id.id), *edge[1:]], limit=1)
            if crew:        # perusahaan yang memang tidak memakai absensi tidak diganggu
                add('no_attendance', 'warn', _('Tidak ada absensi sama sekali di periode ini.'), _('Gajinya tetap dihitung penuh.'), _('Pastikan ia memang bekerja, misalnya di luar kantor.'), _('Absensi'), person)
        if waiting := Leave.search([*overlap, ('state', 'in', ['confirm', 'validate1'])], limit=1):
            add('leave_pending', 'warn', _('Ada cuti yang belum diputuskan.'), _('Potongannya bisa berubah setelah slip dikunci.'), _('Minta atasannya memutuskan dulu.'), _('Cuti'), waiting)
        if asked := self.env['hr.overtime.request'].search([('employee_id', '=', person.id), ('state', '=', 'submitted'), ('date', '>=', slip.date_from), ('date', '<=', slip.date_to)], limit=1):
            add('overtime_pending', 'warn', _('Ada lembur yang belum diputuskan.'), _('Lemburnya belum ikut dibayar.'), _('Minta atasannya memutuskan dulu.'), _('Lembur'), asked)

        # karyawan yang keluar
        leaving = self.env['hcm.offboarding'].search([('employee_id', '=', person.id), ('state', 'in', ['draft', 'scheduled'])], limit=1)
        if leaving and leaving.last_day and leaving.last_day <= slip.date_to:
            if leaving.open_assets:
                add('clearance', 'warn', _('Akan keluar, dan %s aset belum dikembalikan.', leaving.open_assets), _('Setelah gaji terakhir dibayar, asetnya lebih sulit ditagih.'), _('Selesaikan serah terimanya dulu.'), _('Keluar kerja'), leaving)
            if debts := self.env['hcm.cash.advance'].search([('employee_id', '=', person.id), ('state', '=', 'paid')]):
                add('advance_leaving', 'warn', _('Akan keluar, dan kasbonnya masih %s.', money(sum(debts.mapped('remaining')))), _('Sisanya tidak terpotong lagi sesudah slip ini.'), _('Potong sisanya di slip ini, atau catat pelunasannya.'),
                    _('Kasbon'), debts[0])
        # pemetaan akun: selisihnya diam-diam masuk akun bawaan jurnal bila hanya sebagian komponen yang dipetakan
        mapped, gap = False, 0.0
        for line in slip.line_ids.filtered('total'):
            rule = line.salary_rule_id.with_company(slip.company_id)
            mapped = mapped or bool(rule.account_debit_id or rule.account_credit_id)
            gap += line.total * (bool(rule.account_debit_id) - bool(rule.account_credit_id))
        if mapped and not slip.currency_id.is_zero(gap):
            add('accounts', 'warn', _('Jurnal gajinya belum seimbang %s.', money(abs(gap))), _('Selisihnya dicatat ke akun bawaan jurnal gaji.'), _('Lengkapi akun debit dan kredit di Payroll ▸ Konfigurasi ▸ Gaji ▸ Aturan.'), _('Struktur gaji'), slip.struct_id)
        return out
