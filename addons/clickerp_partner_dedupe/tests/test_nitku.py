from odoo.exceptions import ValidationError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase

NPWP = '0234567899012000'


@tagged('post_install', '-at_install', 'clickerp_partner_dedupe')
class TestNitku(TransactionCase):
    """Nomor cabang pajak hanya disimpan di satu tempat, yaitu identitas TKU yang dibaca e-Faktur."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_str('clickerp_dedupe.override_mode', 'warn')
        cls.office = cls.env['res.partner'].create({'name': 'PT Pusat Uji Nitku', 'country_id': cls.env.ref('base.id').id, 'vat': NPWP})

    def branch(self, name='Cabang Uji Nitku', **vals):
        return self.env['res.partner'].create({'name': name, 'parent_id': self.office.id, 'country_id': self.office.country_id.id, **vals})

    def test_typed_number_is_the_tku(self):
        branch = self.branch(nitku_code=NPWP + '000007')
        self.assertEqual(branch._get_additional_identifier('ID_TKU'), '000007')
        self.assertEqual(branch.nitku_code, NPWP + '000007')

    def test_six_digits_or_punctuation_are_enough(self):
        self.assertEqual(self.branch(nitku_code='000007').nitku_code, NPWP + '000007')
        self.assertEqual(self.branch('Cabang Dua', nitku_code='0234567899012000-000008').nitku_code, NPWP + '000008')

    def test_tku_typed_beside_the_npwp_is_shown_and_guarded(self):
        first = self.branch(additional_identifiers={'ID_TKU': '000007'})
        self.assertEqual(first.nitku_code, NPWP + '000007')
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.branch('Cabang Kembar', additional_identifiers={'ID_TKU': '000007'})
        self.assertTrue(self.branch('Cabang Lain', additional_identifiers={'ID_TKU': '000008'}))

    def test_other_identifiers_are_kept(self):
        branch = self.branch(additional_identifiers={'DUNS': '372441183'})
        branch.nitku_code = '000007'
        self.assertEqual(branch.additional_identifiers, {'DUNS': '372441183', 'ID_TKU': '000007'})
        branch.nitku_code = False
        self.assertEqual(branch.additional_identifiers, {'DUNS': '372441183'})
        self.assertFalse(branch.nitku_code)

    def test_wrong_number_is_refused(self):
        for wrong in ('0999999998012000000007', '12345', 'bukan angka'):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.branch(nitku_code=wrong)
        self.assertEqual(self.office.vat, NPWP, 'NPWP induknya tidak ikut berubah')

    def test_npwp_is_taken_from_the_nitku(self):
        partner = self.env['res.partner'].create({'name': 'PT Tanpa NPWP Uji', 'country_id': self.office.country_id.id, 'nitku_code': '0345678908012000000000'})
        self.assertEqual(partner.vat, '0345678908012000')

    def test_search(self):
        branch = self.branch(nitku_code='000007')
        Partner = self.env['res.partner']
        self.assertEqual(Partner.search([('nitku_code', '!=', False), ('id', 'in', (self.office | branch).ids)]), branch)
        self.assertEqual(Partner.search([('nitku_code', '=', False), ('id', 'in', (self.office | branch).ids)]), self.office)
        self.assertIn(branch, Partner.search([('nitku_code', 'ilike', '000007')]))

    def test_typed_on_the_form(self):
        form = Form(self.branch())
        form.nitku_code = '000007'
        self.assertEqual(form.save()._get_additional_identifier('ID_TKU'), '000007')
