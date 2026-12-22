from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase
from odoo.tools import BinaryBytes


@tagged('post_install', '-at_install', 'clickerp_bank_import', 'zf1')
class TestImportZeroFriction(TransactionCase):
    """Kecocokan mitra punya alasan & keyakinan; pemetaan kolom diingat per jurnal (ZF-023)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.journal = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.Wiz = cls.env['clickerp.bank.import']
        cls.partner = cls.env['res.partner'].create({'name': 'PT Maju Uji ZF'})

    def _wiz(self, text='x', **kw):
        return self.Wiz.create({'journal_id': self.journal.id, 'file': BinaryBytes(text.encode(), 'm.csv'), 'filename': 'm.csv', **kw})

    def test_wildcards_in_name_do_not_match(self):
        wiz = self._wiz()
        self.assertFalse(wiz._match_partner({'partner_name': 'PT Maju Uji %'})['partner'])
        self.assertFalse(wiz._match_partner({'partner_name': 'PT Maju_Uji ZF'})['partner'])

    def test_match_reports_confidence(self):
        wiz = self._wiz()
        res = wiz._match_partner({'partner_name': 'pt maju uji zf'})
        self.assertEqual((res['partner'], res['confidence']), (self.partner, 'medium'))
        self.env['res.partner.bank'].create({'account_number': '123-456-7890', 'partner_id': self.partner.id})
        res = wiz._match_partner({'account_number': '1234567890'})
        self.assertEqual((res['partner'], res['confidence']), (self.partner, 'high'))

    def test_account_shared_by_two_partners_is_not_guessed(self):
        other = self.env['res.partner'].create({'name': 'PT Lain Uji ZF'})
        for p in (self.partner, other):
            self.env['res.partner.bank'].create({'account_number': '5550001112', 'partner_id': p.id})
        self.assertFalse(self._wiz()._match_partner({'account_number': '5550001112'})['partner'])

    def test_import_marks_line_and_remembers_mapping(self):
        text = 'tgl_x;ket_x;nil_x;nama_x\n2031-03-01;Transfer;5000;PT Maju Uji ZF\n'
        opts = {'col_date': 'tgl_x', 'col_label': 'ket_x', 'col_amount': 'nil_x', 'col_partner': 'nama_x', 'delimiter': ';'}
        action = self._wiz(text, **opts).action_import()
        line = self.env['account.bank.statement.line'].search(action['domain'])
        self.assertEqual(line.partner_id, self.partner)
        self.assertEqual(line.clickerp_partner_confidence, 'medium')
        f = Form(self.Wiz.with_context(default_journal_id=self.journal.id))
        self.assertEqual((f.col_date, f.col_partner, f.delimiter), ('tgl_x', 'nama_x', ';'))
