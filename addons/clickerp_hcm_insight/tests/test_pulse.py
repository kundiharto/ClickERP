from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_hcm.tests.common import HcmCase


@tagged('post_install', '-at_install')
class TestPulse(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.alone = cls.env['res.company'].create({'name': 'Perusahaan Survei Uji'})
        cls.hr_manager.company_ids += cls.alone
        cls.depts = cls.env['hr.department'].create([{'name': f'Bagian {n}', 'company_id': cls.alone.id} for n in ('A', 'B', 'C')])
        cls.users = [new_test_user(cls.env, f'penjawab_{n}', groups='base.group_user', company_id=cls.alone.id, company_ids=[(6, 0, cls.alone.ids)]) for n in range(13)]
        sizes = [0] * 6 + [1] * 5 + [2] * 2
        cls.env['hr.employee'].with_context(hcm_no_onboarding=True).create([{'name': f'Penjawab {n}', 'user_id': user.id, 'company_id': cls.alone.id, 'department_id': cls.depts[sizes[n]].id} for n, user in enumerate(cls.users)])

    def survey(self, by_department=True):
        pulse = self.env['hcm.pulse'].with_user(self.hr_manager).with_context(allowed_company_ids=self.alone.ids).create({'name': 'Survei Uji', 'company_id': self.alone.id, 'by_department': by_department,
                                              'question_ids': [(5,), (0, 0, {'name': 'Nyaman', 'sequence': 1}), (0, 0, {'name': 'Beban', 'sequence': 2}), (0, 0, {'name': 'Usul', 'kind': 'text', 'sequence': 3})]})
        pulse.action_open()             # sebagai Manajer SDM, bukan sistem
        return self.env['hcm.pulse'].browse(pulse.id)

    def close(self, pulse):
        pulse.with_user(self.hr_manager).with_context(allowed_company_ids=self.alone.ids).action_close()

    def fill(self, pulse, who, scores=(5, 2), text=''):
        first, second, usul = pulse.question_ids
        self.env['hcm.pulse'].with_user(self.users[who]).submit(pulse.id, {str(first.id): str(scores[0]), str(second.id): str(scores[1]), str(usul.id): text})

    def test_answers_have_no_owner(self):
        """Skemanya sendiri tidak punya tempat untuk menyimpan orang, waktu, atau penanda satu pengisian."""
        self.env.cr.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'hcm_pulse_answer'")
        self.assertEqual({row[0] for row in self.env.cr.fetchall()}, {'id', 'pulse_id', 'group_id', 'question_id', 'score', 'comment'})
        self.env.cr.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'hcm_pulse_ticket'")
        self.assertEqual({row[0] for row in self.env.cr.fetchall()}, {'id', 'pulse_id', 'group_id', 'employee_id', 'done'})

    def test_rows_cannot_be_matched(self):
        """Setiap kiriman menulis ulang semuanya: nomor transaksinya sama, jadi tidak menunjukkan siapa yang baru mengisi."""
        pulse = self.survey()
        for who in range(3):
            self.fill(pulse, who, text=f'usul {who}')
        self.env.cr.execute('SELECT COUNT(DISTINCT xmin::text) FROM hcm_pulse_answer WHERE pulse_id = %s', [pulse.id])
        self.assertEqual(self.env.cr.fetchone()[0], 1)
        self.env.cr.execute('SELECT COUNT(DISTINCT xmin::text), COUNT(*) FROM hcm_pulse_ticket WHERE pulse_id = %s', [pulse.id])
        self.assertEqual(self.env.cr.fetchone(), (1, 13))
        self.env.cr.execute('SELECT MIN(id) FROM hcm_pulse_answer WHERE pulse_id = %s', [pulse.id])
        low = self.env.cr.fetchone()[0]
        self.fill(pulse, 3)
        self.env.cr.execute('SELECT COUNT(*) FROM hcm_pulse_answer WHERE pulse_id = %s AND id <= %s', [pulse.id, low + 8])       # nomor lama semuanya diganti
        self.assertEqual(self.env.cr.fetchone()[0], 0)

    def test_nobody_reads_raw_rows(self):
        admin = self.env.ref('base.user_admin')
        for model in ('hcm.pulse.answer', 'hcm.pulse.ticket', 'hcm.pulse.group'):
            for user in (self.hr_manager, admin):
                self.assertFalse(self.env[model].with_user(user).has_access('read'), model)

    def test_groups_are_fixed_at_opening(self):
        pulse = self.survey()
        groups = self.env['hcm.pulse.group'].search([('pulse_id', '=', pulse.id)])
        self.assertEqual(sorted(groups.mapped('name')), ['Bagian A', 'Bagian B dan departemen lain'])       # Bagian C hanya dua orang
        with self.assertRaises(UserError):
            pulse.with_user(self.hr_manager).sudo(False).write({'by_department': False})
        with self.assertRaises(UserError):
            pulse.question_ids[0].name = 'Diganti'

    def test_once_only(self):
        pulse = self.survey()
        self.assertEqual(self.env['hcm.pulse'].with_user(self.users[0])._mine(), pulse)
        self.fill(pulse, 0)
        with self.assertRaises(UserError):
            self.fill(pulse, 0)
        self.assertTrue(self.env['hcm.pulse'].with_user(self.users[0]).get_form(pulse.id)['done'])
        self.assertEqual(pulse.answered, 1)
        with self.assertRaises(UserError):              # bukan karyawan perusahaan ini
            self.env['hcm.pulse'].with_user(self.staff_user).submit(pulse.id, {})

    def test_results_wait_for_closing(self):
        pulse = self.survey()
        for who in range(6):
            self.fill(pulse, who, text='rahasia')
        self.assertFalse(pulse.result_ids)
        self.assertFalse(pulse.comments_html)
        self.assertEqual(pulse.result_state, 'waiting')

    def test_too_few_answers(self):
        pulse = self.survey()
        for who in range(4):
            self.fill(pulse, who, text='rahasia')
        self.close(pulse)
        self.assertEqual((pulse.result_state, len(pulse.result_ids), pulse.comments_html), ('hidden', 0, False))
        self.assertFalse(self.env['hcm.pulse.answer'].sudo().search([('pulse_id', '=', pulse.id)]))         # komentarnya ikut dihapus

    def test_small_group_takes_another_with_it(self):
        """6 orang di A, 2 di kelompok lain: menampilkan A berarti membocorkan yang dua orang lewat selisih."""
        pulse = self.survey()
        for who in range(6):
            self.fill(pulse, who)
        for who in (6, 7):
            self.fill(pulse, who, scores=(1, 1))
        self.close(pulse)
        overall = pulse.result_ids.filtered(lambda r: not r.group_name)
        self.assertEqual([round(r.average, 1) for r in overall], [4.0, 1.8])
        parts = pulse.result_ids - overall
        self.assertEqual(set(parts.mapped('status')), {'hidden'})
        self.assertEqual((sum(parts.mapped('average')), sum(parts.mapped('count'))), (0, 0))

    def test_visible_groups(self):
        pulse = self.survey()
        for who in range(12):
            self.fill(pulse, who, scores=(5, 5) if who < 6 else (3, 3), text=f'usul {who % 2}')
        self.close(pulse)
        rows = {(r.group_name, r.question_id.name): (r.average, r.favorable, r.count) for r in pulse.result_ids}
        self.assertEqual(rows['Bagian A', 'Nyaman'], (5, 100, 6))
        self.assertEqual(rows['Bagian B dan departemen lain', 'Nyaman'], (3, 0, 6))
        self.assertEqual(rows[False, 'Nyaman'], (4, 50, 12))
        self.assertFalse(self.env['hcm.pulse.ticket'].sudo().search([('pulse_id', '=', pulse.id)]))
        left = self.env['hcm.pulse.answer'].sudo().search([('pulse_id', '=', pulse.id)])
        self.assertEqual((len(left), any(left.mapped('score')), bool(left.group_id)), (12, False, False))

    def test_comments_have_their_own_reader_and_age(self):
        pulse = self.survey()
        for who in range(6):
            self.fill(pulse, who, text='<b>usul</b>')
        self.close(pulse)
        self.alone_policy = self.env['hcm.policy']._for(self.alone)
        for user in (self.hr_user, self.hr_manager):
            user.company_ids |= self.alone
        see = lambda user: pulse.with_user(user).with_context(allowed_company_ids=self.alone.ids).comments_html  # noqa: E731
        self.assertIn('&lt;b&gt;', see(self.hr_manager))
        self.assertFalse(see(self.hr_user))
        self.env['hcm.pulse']._cron_pulse()
        self.assertTrue(pulse.comments_html)
        pulse.closed_on = fields.Date.today() - timedelta(days=self.alone_policy.pulse_comment_days + 1)
        self.env['hcm.pulse']._cron_pulse()
        pulse.invalidate_recordset()
        self.assertFalse(pulse.comments_html)
        self.assertTrue(pulse.result_ids)

    def test_limit_never_below_five(self):
        with self.assertRaises(Exception), self.env.cr.savepoint():
            self.policy.write({'pulse_min': 4})
            self.policy.flush_recordset()
        tiny = self.env['res.company'].create({'name': 'Kecil Uji'})
        with self.assertRaises(UserError):
            self.env['hcm.pulse'].create({'name': 'Kecil', 'company_id': tiny.id}).action_open()

    def test_ai_needs_permission_and_enough_comments(self):
        pulse = self.survey()
        for who in range(6):
            self.fill(pulse, who, text='usul' if who < 4 else '')
        self.close(pulse)
        with self.assertRaises(UserError):
            pulse.action_summarize_comments()
        self.hr_user.company_ids |= self.alone
        with self.assertRaises(AccessError):
            pulse.with_user(self.hr_user).with_context(allowed_company_ids=self.alone.ids).action_summarize_comments()

    def test_ai_draft(self):
        pulse = self.survey()
        for who in range(6):
            self.fill(pulse, who, text='Penjawab ingin jadwal lebih awal')
        self.close(pulse)
        assist = type(self.env['hcm.ai.assist'])
        with patch.object(assist, '_draft', lambda s, purpose, task, text, shape, names=(), company=None: {'tema': ['Jadwal'], 'usulan': []}):
            pulse.action_summarize_comments()
        self.assertIn('Jadwal', pulse.summary)
        with self.assertRaises(UserError):              # tanpa tiruan: bantuan AI mati
            pulse.action_summarize_comments()
