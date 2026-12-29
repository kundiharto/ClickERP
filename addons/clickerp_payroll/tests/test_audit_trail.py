"""Jejak Audit menampilkan setiap perubahan yang memengaruhi gaji: siapa, nilai lama, dan nilai baru."""
from lxml import etree
from markupsafe import Markup

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tools import format_date, formatLang, html2plaintext
from odoo.tools.safe_eval import safe_eval

from ..models.audit import difference
from .test_payroll import PayrollCommon


@tagged('post_install', '-at_install', 'clickerp_payroll')
class TestAuditTrail(PayrollCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.officer, cls.manager = cls.env['res.users'].with_context(no_reset_password=True).create([
            {'name': 'Jejak %s' % name, 'login': 'jejak_%s' % name, 'group_ids': [Command.set([cls.env.ref('clickerp_payroll.group_payroll_%s' % name).id])]}
            for name in ('user', 'manager')])

    def _trail(self, *records):
        """Isi Jejak Audit untuk data itu, dibaca Manajer Payroll lewat menunya."""
        self.env.flush_all()
        self.cr.precommit.run()   # riwayat perubahan nilai ditulis di akhir transaksi
        self.env.invalidate_all()
        domain = safe_eval(self.env.ref('clickerp_payroll.action_audit_trail').domain)
        found = self.env['mail.message'].with_user(self.manager).search(domain)
        return found.filtered(lambda m: any(m.model == r._name and m.res_id == r.id for r in records))

    def _digits(self, messages):
        return ''.join(c for c in ' '.join(html2plaintext(m.body) for m in messages) if c.isalnum() or c in ' →')

    def assertChange(self, messages, *parts):
        text = self._digits(messages)
        for part in parts:
            self.assertIn(part, text)

    def _start(self, *records):
        self._trail(*records).sudo().unlink()

    def test_audit_wage(self):
        employee = self._emp()
        self._start(employee)
        employee.with_user(self.manager).wage = 9500000
        found = self._trail(employee)
        self.assertChange(found, '8000000', '9500000')
        self.assertEqual(found.author_id, self.manager.partner_id)

    def test_audit_empty_value_in_indonesian(self):
        """Inti menulis “None” untuk nilai yang kosong. Yang dibaca pengguna: Kosong, juga pada riwayat lama."""
        employee = self._emp()
        self._start(employee)
        employee.job_title = 'Teknisi'
        text = '\n'.join(self._trail(employee).mapped('payroll_change')) or ''
        message = employee.sudo().message_ids[:1]
        for body, expected in (
                ('<div>None → <b>Aktif</b> <i>(Status Kerja)</i></div>', 'Kosong → Aktif (Status Kerja)'),
                ('<div>Aktif → <b>None</b> <i>(Status Kerja)</i></div>', 'Aktif → Kosong (Status Kerja)'),
                ('<div><em>PT A: </em>None → <b>Rp 5</b> <i>(Gaji)</i></div>', 'PT A: Kosong → Rp 5 (Gaji)'),
                ('<div>None <b>Such</b> → <b>Nonet</b> <i>(Catatan)</i></div>', 'None Such → Nonet (Catatan)')):
            message.body = Markup(body)
            self.assertEqual(message.payroll_change, expected)
        self.assertNotIn('None', text)

    def test_audit_adjustment(self):
        rule = self.struct.rule_ids.filtered(lambda r: r.input_usage in ('employee', 'both'))[:1]
        adjustment = self.env['hr.salary.attachment'].create({'employee_id': self._emp().id, 'salary_rule_id': rule.id, 'amount': 100000, 'date_start': self.start})
        self._start(adjustment)
        adjustment.with_user(self.officer).amount = 250000
        self.assertChange(self._trail(adjustment), '100000', '250000')

    def test_audit_manual_payslip_line(self):
        slip = self._slip(self._emp())
        self._start(slip)
        line = slip.line_ids.filtered(lambda l: l.code == 'BASIC')
        slip.with_user(self.officer).write({'line_ids': [Command.update(line.id, {'total': 7000000})]})
        found = self._trail(slip)
        self.assertChange(found, line.name, '8000000', '7000000')
        self.assertIn(self.officer.partner_id, found.author_id)

    def test_audit_payslip_input(self):
        slip = self._slip(self._emp())
        rule = self.struct.rule_ids.filtered(lambda r: r.input_usage in ('payslip', 'both'))[:1]
        self._start(slip)
        mine = slip.with_user(self.officer)
        mine.write({'input_line_ids': [Command.create({'salary_rule_id': rule.id, 'amount': 111000})]})
        entry = mine.input_line_ids.filtered(lambda i: i.amount == 111000)
        self.assertChange(self._trail(slip), rule.name, '111000')
        mine.write({'input_line_ids': [Command.update(entry.id, {'amount': 222000})]})
        self.assertChange(self._trail(slip), '111000 → 222000')
        self._start(slip)
        mine.write({'input_line_ids': [Command.delete(entry.id)]})
        self.assertChange(self._trail(slip), rule.name, '222000')

    def test_audit_worked_days(self):
        slip = self._slip(self._emp())
        self._start(slip)
        day = slip.worked_days_line_ids[:1]
        slip.with_user(self.officer).write({'worked_days_line_ids': [Command.update(day.id, {'number_of_days': 7})]})
        self.assertChange(self._trail(slip), '22 → 7')

    def test_audit_rate(self):
        rate = self.env['hr.rule.parameter'].create({'name': 'Tarif Uji', 'code': 'tarif_uji_jejak', 'parameter_version_ids': [
            Command.create({'date_from': '2037-01-01', 'parameter_value': '111'})]})
        self._start(rate)
        mine = rate.with_user(self.manager)
        mine.write({'parameter_version_ids': [Command.update(rate.parameter_version_ids.id, {'parameter_value': '222'})]})
        self.assertChange(self._trail(rate), '111 → 222')
        mine.write({'parameter_version_ids': [Command.create({'date_from': '2038-01-01', 'parameter_value': '333'})]})
        self.assertChange(self._trail(rate), '333')
        self._start(rate)
        rate.parameter_version_ids.filtered(lambda v: v.parameter_value == '333').with_user(self.manager).unlink()
        found = self._trail(rate)
        self.assertChange(found, '333')
        self.assertEqual(found.author_id, self.manager.partner_id)

    def test_calculation_itself_leaves_no_note(self):
        """Hitung Ulang mengganti semua baris; yang dicatat hanya perbuatan orang."""
        slip = self._slip(self._emp())
        self._start(slip)
        slip.with_user(self.officer).action_compute_sheet()
        slip.with_user(self.officer).write({'line_ids': [Command.update(slip.line_ids[0].id, {'total': slip.line_ids[0].total})]})
        self.assertFalse(self._trail(slip).filtered(lambda m: m.message_type == 'notification'))

    def test_caller_cannot_silence_the_note(self):
        slip = self._slip(self._emp())
        self._start(slip)
        line = slip.line_ids.filtered(lambda l: l.code == 'BASIC')
        line.with_user(self.officer).with_context(payslip_engine=True, tracking_disable=True, mail_notrack=True).total = 6500000
        self.assertChange(self._trail(slip), '8000000 → 6500000')

    def test_correction_is_not_logged_line_by_line(self):
        slip = self._slip(self._emp())
        slip.action_validate()
        self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(slip.ids)]}).action_correct()
        others = self.Slip.search([('employee_id', '=', slip.employee_id.id)]) - slip
        self.assertEqual(len(others), 2, 'pembalik dan penggantinya')
        self.assertFalse(self._trail(*others).filtered(lambda m: 'manual' in m.body))

    def test_outside_context_does_not_unlock_a_validated_line(self):
        slip = self._slip(self._emp())
        slip.action_validate()
        with self.assertRaises(UserError):
            slip.line_ids[0].with_context(payslip_engine=True).total = 1

    def test_search_by_employee(self):
        slip, other = self._slip(self._emp('Wulan Jejak')), self._slip(self._emp('Damar Jejak'))
        for each in (slip, other):
            each.line_ids.filtered(lambda l: l.code == 'BASIC').total = 7100000
        found = self._trail(slip, other, slip.employee_id, other.employee_id)
        mine = found.filtered_domain([('id', 'in', self.env['mail.message'].search([('payroll_employee', 'ilike', 'wulan jejak')]).ids)])
        self.assertEqual(set(mine.mapped('payroll_employee')), {'Wulan Jejak'})
        self.assertEqual(set(mine.mapped('payroll_kind')), {'Slip Gaji', 'Data Karyawan'})
        self.assertEqual(set((found - mine).mapped('payroll_employee')), {'Damar Jejak'})

    def test_long_rate_table_shows_only_the_difference(self):
        table = str([[n * 1000, n] for n in range(200)])
        old, new = difference(table, table.replace('[150000, 150]', '[150000, 175]'))
        self.assertIn('150]', old)
        self.assertIn('175]', new)
        self.assertLess(max(len(old), len(new)), 80)
        self.assertEqual(difference('1', '2'), ('1', '2'))

    def test_first_view_keeps_every_kind_of_change(self):
        """Saringan yang menyala sejak dibuka membuang catatan rutin, bukan perubahannya."""
        slip = self._slip(self._emp())
        rule = self.struct.rule_ids.filtered(lambda r: r.input_usage in ('payslip', 'both'))[:1]
        rate = self.env['hr.rule.parameter'].create({'name': 'Tarif Uji', 'code': 'tarif_uji_saringan'})
        routine = self._trail(slip)
        self.assertTrue(routine)
        slip.write({'input_line_ids': [Command.create({'salary_rule_id': rule.id, 'amount': 111000})]})
        slip.input_line_ids.filtered(lambda i: i.amount == 111000).unlink()
        rate.write({'parameter_version_ids': [Command.create({'date_from': '2037-01-01', 'parameter_value': '111'})]})
        rate.parameter_version_ids.unlink()
        search = etree.fromstring(self.env.ref('clickerp_payroll.view_audit_search').arch)
        shown = self._trail(slip, rate).filtered_domain(safe_eval(search.find('.//filter[@name="values"]').get('domain')))
        amount, day = formatLang(self.env, 111000, digits=0), format_date(self.env, '2037-01-01')
        self.assertEqual(sorted(shown.mapped('payroll_change')), sorted([
            f'Ditambahkan manual: {rule.name} (Nilai {amount})', f'Dihapus manual: {rule.name} (Nilai {amount})',
            f'Tarif ditambahkan, berlaku mulai {day}: 111', f'Tarif yang berlaku mulai {day} dihapus: 111']))
        self.assertEqual({m.payroll_employee for m in shown if m.model == 'hr.rule.parameter'}, {'Tarif Uji'}, 'tarif disebut namanya')
        self.assertIn('search_default_values', self.env.ref('clickerp_payroll.action_audit_trail').context)

    def test_change_reads_as_plain_lines(self):
        message = self.env['mail.message'].new({'body': '<b>Per 1 Jan</b><div>A → <b>B</b> <i>(Gaji)</i><br>C → <b>D</b> <i>(PTKP)</i></div>'})
        self.assertEqual(message.payroll_change, 'Per 1 Jan\nA → B (Gaji)\nC → D (PTKP)')
