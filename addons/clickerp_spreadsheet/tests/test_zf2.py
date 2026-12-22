from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

NO_AI = 'odoo.addons.clickerp_ai.models.ai_core.AiConversation._get_provider'


@tagged('post_install', '-at_install', 'clickerp_spreadsheet', 'zf2')
class TestSheetWithoutAi(TransactionCase):
    """Tanpa kunci AI, "Tanya AI" memakai templat dan aturan rumus (ZF-035)."""

    def setUp(self):
        super().setUp()
        self.startPatcher(patch(NO_AI, lambda s: None))
        Doc = self.env['clickerp.documents.document']
        self.doc = Doc.browse(Doc.sheet_create('ZF'))

    def test_build_uses_matching_template(self):
        self.doc.sheet_ai_build('buat RAB renovasi dapur')
        self.assertIn('RAB', [s['name'] for s in self.doc._sheet_data()['sheets']])

    def test_build_without_match_says_so(self):
        with self.assertRaises(UserError):
            self.doc.sheet_ai_build('qwerty zxcv')

    def test_formula_rules(self):
        for ask, want in {'jumlahkan kolom B': '=SUM(B:B)', 'rata-rata dari C2:C10': '=AVERAGE(C2:C10)', 'nilai terbesar kolom D': '=MAX(D:D)',
                          'PPN 11% dari E5': '=E5*0.11'}.items():
            self.assertEqual(self.doc.sheet_ai_formula(ask)['formula'], want, ask)
        with self.assertRaises(UserError):
            self.doc.sheet_ai_formula('sesuatu yang rumit')

    def test_explain_rules(self):
        text = self.doc.sheet_ai_explain('=IF(SUM(A1:A3)>0,1,0)')
        self.assertIn('SUM', text)
        self.assertIn('IF', text)
