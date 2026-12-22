from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

NO_AI = 'odoo.addons.clickerp_ai.models.ai_core.AiConversation._get_provider'


@tagged('post_install', '-at_install', 'clickerp_marketing_automation', 'zf2')
class TestTemplateChoices(TransactionCase):
    """Kupon dan daftar yang sudah ada bisa dipilih; AI tidak wajib (ZF-037)."""

    def _campaign(self):
        return self.env['marketing.campaign'].create({'name': 'Baru'})

    def _wizard(self, key, **vals):
        return self.env['marketing.campaign.template.wizard'].create({'campaign_id': self._campaign().id, 'template': key, **vals})

    def test_existing_program_is_used(self):
        program = self.env['loyalty.program'].create({'name': 'Kupon Milik ZF', 'program_type': 'coupons'})
        before = self.env['loyalty.program'].search_count([])
        wiz = self._wizard('birthday_discount', loyalty_program_id=program.id)
        self.assertFalse(wiz.side_effects)
        wiz.action_apply()
        self.assertEqual(wiz.campaign_id.activity_ids.loyalty_program_id, program)
        self.assertEqual(self.env['loyalty.program'].search_count([]), before)

    def test_discount_of_new_program(self):
        self.env['loyalty.program'].search([('name', '=', 'Diskon Ulang Tahun')]).name = 'Lain'
        wiz = self._wizard('birthday_discount', discount=25)
        self.assertIn('25', wiz.side_effects)
        wiz.action_apply()
        self.assertEqual(wiz.campaign_id.activity_ids.loyalty_program_id.reward_ids.discount, 25)
        with self.assertRaises(UserError):
            self._wizard('birthday_discount', discount=0).action_apply()

    def test_existing_list_is_used(self):
        mlist = self.env['mailing.list'].create({'name': 'Daftar Milik ZF'})
        wiz = self._wizard('double_optin', list_id=mlist.id)
        wiz.action_apply()
        self.assertEqual(wiz.campaign_id.activity_ids.list_ids, mlist)

    def test_description_without_ai_picks_template(self):
        with patch(NO_AI, lambda s: None):
            wiz = self.env['marketing.campaign.ai.wizard'].create({'campaign_id': self._campaign().id, 'prompt': 'kirim kupon diskon ulang tahun'})
            wiz.action_generate()
            self.assertEqual(wiz.campaign_id.activity_ids.mapped('activity_type'), ['coupon'])
            vague = self.env['marketing.campaign.ai.wizard'].create({'campaign_id': self._campaign().id, 'prompt': 'qwerty'})
            with self.assertRaises(UserError):
                vague.action_generate()
