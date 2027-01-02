from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_l10n_id_tax')
class TestMissingCountry(TransactionCase):
    """Alamat kirim yang negaranya belum diisi pernah dianggap luar negeri, sehingga PPN-nya hilang dari penawaran."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.home, cls.abroad = cls.env.ref('base.id'), cls.env.ref('base.sg')
        Position = cls.env['account.fiscal.position']
        Position.search([('company_id', '=', cls.env.company.id)]).auto_apply = False
        cls.local = Position.create({'name': 'Dalam Negeri Uji', 'auto_apply': True, 'country_id': cls.home.id, 'sequence': 1})
        cls.foreign = Position.create({'name': 'Luar Negeri Uji', 'auto_apply': True, 'sequence': 2})
        cls.buyer = cls.env['res.partner'].with_context(skip_dedupe_check=True).create({'name': 'Pembeli Uji Negara', 'country_id': cls.home.id})
        cls.place = cls.env['res.partner'].with_context(skip_dedupe_check=True).create({'name': 'Gudang Uji Negara', 'parent_id': cls.buyer.id, 'type': 'delivery', 'street': 'Jalan Uji 1'})
        cls.place.country_id = False

    def position(self):
        return self.env['account.fiscal.position']._get_fiscal_position(self.buyer, delivery=self.place)

    def test_an_address_without_country_follows_the_customer(self):
        self.assertEqual(self.position(), self.local)

    def test_an_address_abroad_stays_abroad(self):
        self.place.country_id = self.abroad
        self.assertEqual(self.position(), self.foreign)

    def test_a_chosen_position_still_wins(self):
        self.place.property_account_position_id = self.foreign
        self.assertEqual(self.position(), self.foreign)
