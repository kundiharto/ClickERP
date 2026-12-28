from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

NPWP = '0123456782012000'


@tagged('post_install', '-at_install', 'clickerp_l10n_id_tax')
class TestBranchTku(TransactionCase):
    """Faktur untuk cabang harus membawa nomor cabangnya. Selama ini berkas e-Faktur selalu memakai nomor kantor pusat."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        indonesia = cls.env.ref('base.id')
        cls.env.company.partner_id.write({'country_id': indonesia.id, 'vat': '0999999998012000'})
        cls.account = cls.env['account.account'].create({'code': '999328', 'name': 'Pendapatan Uji Cabang', 'account_type': 'income'})
        cls.tax = cls.env['account.tax'].create({'name': 'PPN Uji Cabang', 'amount': 11, 'amount_type': 'percent', 'type_tax_use': 'sale', 'clickerp_ppn_kind': 'ppn'})
        Partner = cls.env['res.partner'].with_context(skip_dedupe_check=True)
        cls.office = Partner.create({'name': 'RS Uji Pusat', 'vat': NPWP, 'country_id': indonesia.id})
        cls.branch = Partner.create({'name': 'RS Uji Cabang Medan', 'parent_id': cls.office.id, 'type': 'invoice', 'country_id': indonesia.id,
                                     'city': 'Medan', 'additional_identifiers': {'ID_TKU': '000007'}})
        cls.person = Partner.create({'name': 'Bagian Keuangan Medan', 'parent_id': cls.branch.id, 'country_id': indonesia.id})
        cls.head_person = Partner.create({'name': 'Bagian Keuangan Pusat', 'parent_id': cls.office.id, 'country_id': indonesia.id})

    def _invoice(self, partner):
        move = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': partner.id, 'invoice_date': fields.Date.today(),
            'invoice_line_ids': [Command.create({'name': 'Jual', 'quantity': 1, 'price_unit': 1000, 'account_id': self.account.id, 'tax_ids': [Command.set(self.tax.ids)]})]})
        move.action_post()
        return move

    def _buyer(self, partner):
        vals = {}
        self._invoice(partner)._l10n_id_coretax_build_invoice_vals(vals)
        return vals

    def test_branch_number_reaches_the_file(self):
        vals = self._buyer(self.branch)
        self.assertEqual(vals['BuyerIDTKU'], NPWP + '000007')
        self.assertEqual((vals['BuyerTin'], vals['BuyerName']), (NPWP, 'RS Uji Cabang Medan'))

    def test_a_person_at_the_branch_uses_the_branch_number(self):
        self.assertEqual(self._buyer(self.person)['BuyerIDTKU'], NPWP + '000007')

    def test_head_office_stays_000000(self):
        self.assertEqual(self._buyer(self.office)['BuyerIDTKU'], NPWP + '000000')
        self.assertEqual(self._buyer(self.head_person)['BuyerIDTKU'], NPWP + '000000')

    def test_number_of_the_parent_is_used_when_the_contact_has_none(self):
        self.office.additional_identifiers = {'ID_TKU': '000003'}
        self.assertEqual(self._buyer(self.head_person)['BuyerIDTKU'], NPWP + '000003')
        self.assertEqual(self._buyer(self.branch)['BuyerIDTKU'], NPWP + '000007')

    def test_shown_on_the_contact_and_the_vat_export(self):
        self.assertEqual(self.branch.clickerp_nitku, NPWP + '000007')
        self.assertEqual(self.person.clickerp_nitku, NPWP + '000007')
        move = self._invoice(self.branch)
        period = self.env['clickerp.tax.vat.period'].create({'year': move.date.year, 'month': str(move.date.month)})
        period.action_compute()
        row = next(r for r in period._export_rows('out') if r[7] == move.name)
        self.assertEqual(row[6], NPWP + '000007')

    def test_number_must_be_six_digits(self):
        for wrong in ('7', '12345A', '0000007'):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.branch.additional_identifiers = {'ID_TKU': wrong}
