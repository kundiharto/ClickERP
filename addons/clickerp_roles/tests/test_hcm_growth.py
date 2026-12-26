from decimal import Decimal
from unittest.mock import patch

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.tests import tagged

from odoo.addons.clickerp_hcm.tests.common import HcmCase


@tagged('post_install', '-at_install')
class TestReviewSources(HcmCase):
    """Penjualan dan layanan sebagai sumber penilaian. Data kosong tidak pernah menjadi nol."""

    def review(self, source, **vals):
        self.env['hr.appraisal.template'].flush_model()
        template = self.env['hr.appraisal.template'].create({'name': f'Uji {source}', 'hcm_indicator_ids': [(0, 0, {'name': 'Uji', 'source': source, 'weight': 100, **vals})]})
        today = fields.Date.context_today(self.env.user)
        record = self.env['hr.appraisal'].create({'employee_id': self.staff.id, 'template_id': template.id, 'hcm_from': today.replace(day=1) - relativedelta(months=2), 'hcm_to': today})
        record.action_confirm()
        return record, record.hcm_line_ids

    def ticket(self, score=False):
        ticket = self.env['clickerp.helpdesk.ticket'].create({'name': 'Tiket Uji', 'user_id': self.staff_user.id, 'company_id': self.company.id})
        if score:
            ticket.write({'rating_score': score, 'rating_date': fields.Datetime.now()})
        return ticket

    def test_csat_without_answers_is_not_zero(self):
        self.ticket()
        record, line = self.review('service_csat')
        self.assertEqual((line.status, record.hcm_status, record.hcm_missing), ('unavailable', 'insufficient', 'Uji'))

    def test_csat_needs_enough_answers(self):
        for score in ('5', '1', '3', False):
            self.ticket(score)
        record, line = self.review('service_csat', min_sample=4)
        self.assertEqual((line.status, line.sample, record.hcm_status), ('insufficient_sample', 3, 'insufficient'))
        self.ticket('5')
        record.action_hcm_refresh()
        self.assertEqual((line.status, line.sample, line.actual), ('available', 4, 70))            # (5+1+3+5) / 4 = 3,5 dari 5

    def test_sales_without_target(self):
        _record, line = self.review('sales_target')
        self.assertEqual(line.status, 'unavailable')
        self.assertIn('target', line.evidence)

    def test_sales_against_target(self):
        day = fields.Date.context_today(self.env.user).replace(day=1) - relativedelta(months=1)
        self.env['clickerp.sales.target'].create({'company_id': self.company.id, 'year': day.year, 'month': str(day.month), 'scope_type': 'user', 'user_id': self.staff_user.id,
                                                  'line_ids': [(5,), (0, 0, {'metric_key': 'net_sales', 'target_value': 1000, 'weight_pct': 100})]})
        engine = type(self.env['clickerp.sales.report.engine'])

        class Result:
            metrics = {'net_sales': {'value': Decimal(800)}}
        with patch.object(engine, '_compute', lambda *a, **k: Result()):
            _record, line = self.review('sales_target')
        self.assertEqual((line.status, line.actual, line.result), ('available', 80, 80))

    def test_person_without_account(self):
        self.staff.user_id = False
        _record, line = self.review('service_sla')
        self.assertEqual(line.status, 'unavailable')

    def test_losses_propose_training(self):
        kind = self.env['hr.skill.type'].create({'name': 'Jual Uji', 'skill_ids': [(0, 0, {'name': 'Membaca Kebutuhan'})], 'skill_level_ids': [(0, 0, {'name': 'Mahir Uji', 'level_progress': 100, 'default_level': True})]})
        reason = self.env['crm.lost.reason'].create({'name': 'Spesifikasi Uji', 'hcm_skill_ids': [(6, 0, kind.skill_ids.ids)]})
        leads = self.env['crm.lead'].create([{'name': f'Peluang {n}', 'type': 'opportunity', 'user_id': self.staff_user.id, 'company_id': self.company.id} for n in range(3)])
        Training = self.env['hcm.training']
        leads[:2].action_set_lost(lost_reason_id=reason.id)
        Training._suggest_from_losses(self.company)
        self.assertFalse(Training.search([('skill_id', '=', kind.skill_ids.id)]))               # dua kejadian belum cukup
        leads[2].action_set_lost(lost_reason_id=reason.id)
        Training._suggest_from_losses(self.company)
        Training._suggest_from_losses(self.company)
        found = Training.search([('skill_id', '=', kind.skill_ids.id)])
        self.assertEqual((len(found), found.reason, found.state, found.member_ids.employee_id), (1, 'lost', 'suggested', self.staff))
        self.assertIn('belum tentu', found.why)
