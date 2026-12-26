import io
from datetime import date
from unittest.mock import patch

from PyPDF2 import PdfReader, PdfWriter

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import PolicyCase


def _blank_pdf():
    writer, out = PdfWriter(), io.BytesIO()
    writer.add_blank_page(200, 200)
    writer.write(out)
    return out.getvalue()


@tagged('post_install', '-at_install', 'clickerp_payroll_policy')
class TestSlipEmail(PolicyCase):

    def setUp(self):
        super().setUp()
        report = self.env.registry['ir.actions.report']
        self.startPatcher(patch.object(report, '_render_qweb_pdf', lambda *args, **kwargs: (_blank_pdf(), 'pdf')))
        self.startPatcher(patch.object(self.env.registry['ir.cron'], '_commit_progress', lambda *args, **kwargs: 60.0))
        self.employee.write({'work_email': 'budi@contoh.test', 'birthday': date(1990, 8, 17)})

    def _valid_slip(self):
        slip = self._slip()
        slip.action_validate()
        return slip

    def test_password_protected_attachment(self):
        slip = self._valid_slip()
        slip.with_user(self.payroll_user).action_send_slip()
        self.assertEqual(slip.email_status, 'queued')
        self.env['hr.payslip']._cron_send_slips()
        mail = slip.email_mail_id
        self.assertEqual(mail.email_to, 'budi@contoh.test')
        reader = PdfReader(io.BytesIO(mail.attachment_ids.raw))
        self.assertTrue(reader.is_encrypted)
        self.assertFalse(reader.decrypt('salah'))
        self.assertTrue(reader.decrypt('17081990'))
        self.assertIn('tanggal lahir Anda', mail.body_html)
        self.assertNotIn('17081990', mail.body_html.replace('Contoh 17 Agustus 1990 menjadi 17081990', ''))
        mail.state = 'exception'
        slip.invalidate_recordset()
        self.assertEqual(slip.email_status, 'failed')
        mail.unlink()
        slip.invalidate_recordset()
        self.assertEqual(slip.email_status, 'sent')

    def test_missing_data_is_named_and_not_sent(self):
        self.employee.birthday = False
        slip = self._valid_slip()
        action = slip.action_send_slip()
        self.assertIn('Budi (tanggal lahirnya belum diisi)', action['params']['message'])
        self.assertEqual(slip.email_status, 'failed')
        self.employee.birthday = date(1990, 8, 17)
        slip.action_send_slip()
        self.assertEqual(slip.email_status, 'queued')

    def test_draft_and_refund_are_never_sent(self):
        with self.assertRaises(UserError):
            self._slip().action_send_slip()
        with self.assertRaises((AccessError, UserError)):
            self._valid_slip().with_user(self.staff_user).action_send_slip()

    def test_automatic_after_validation_and_other_passwords(self):
        policy = self._policy(slip_email_when='validated', slip_password='identity', slip_email_to='private')
        self.employee.write({'identification_id': '3171 0101 0190 0001', 'private_email': 'pribadi@contoh.test'})
        slip = self._valid_slip()
        self.assertEqual(slip.email_status, 'queued')
        self.assertEqual(slip._slip_mail_plan()[:2], ('pribadi@contoh.test', '900001'))
        policy.slip_password = 'none'
        self.assertEqual(slip._slip_mail_plan()[1:], (False, False, ''))

    def test_pay_run_sends_each_once(self):
        run = self.env['hr.payslip.run'].create({'name': 'Uji', 'date_start': date(2025, 6, 1), 'date_end': date(2025, 6, 30), 'struct_id': self.struct.id})
        slip = self._slip()
        slip.payslip_run_id = run
        run.action_validate()
        self.assertEqual(run.email_summary, '1 belum dikirim')
        run.action_send_slips()
        self.env['hr.payslip']._cron_send_slips()
        slip.email_mail_id.unlink()
        run.invalidate_recordset()
        slip.invalidate_recordset()
        self.assertEqual(run.email_summary, '1 terkirim')
        self.assertFalse(run.can_send_slips)


@tagged('post_install', '-at_install', 'clickerp_payroll_policy')
class TestTrial(PolicyCase):

    def test_trial_compares_and_leaves_nothing_behind(self):
        policy = self._policy(state='draft', absence_mode='auto', late_mode='minute', allowance_ids=[Command.create({'name': 'Uang Makan', 'amount': 20000})])
        self._attend_month(skip=(date(2025, 6, 10),))
        paid = self._slip()
        paid.action_validate()
        count = lambda: [self.env[m].search_count([]) for m in ('hr.payslip', 'hr.payslip.policy.day', 'hr.attendance.exception', 'hr.payslip.input', 'account.move')]
        before = count()
        trial = self.env['hr.payroll.policy.trial'].create({'policy_id': policy.id, 'employee_id': self.employee.id, 'month': date(2025, 6, 15)})
        trial.action_calculate()
        self.assertEqual(count(), before)
        lines = {line.name: line for line in trial.line_ids}
        self.assertAlmostEqual(lines['Uang Harian'].amount_trial, 400000)
        self.assertAlmostEqual(lines['Potongan Tidak Hadir'].difference, -17300000 / 21, delta=1)
        self.assertEqual(trial.net_now, paid.net_wage)
        self.assertAlmostEqual(trial.difference, trial.net_trial - trial.net_now)
        self.assertEqual(len(trial.day_ids), 21)
        self.assertEqual(policy.state, 'draft')
