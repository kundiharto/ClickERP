from odoo.tests import BaseCase, tagged

from odoo.addons.clickerp_migration.lib import letters, rules


@tagged('-at_install', 'post_install', 'clickerp_migration')
class TestRules(BaseCase):

    def test_several_values_in_one_field(self):
        self.assertEqual(rules.emails('a@x.example.com; B@y.example.com', 'a@x.example.com', 'belum ada'), (['a@x.example.com', 'B@y.example.com'], ['belum ada']))
        self.assertEqual(rules.phones('022-5550417', '+62 22 5550417', '0812 3456 7890 / 0813 9999 0001'), ['022-5550417', '0812 3456 7890', '0813 9999 0001'])

    def test_a_dummy_number_identifies_nobody(self):
        for text in ('0000000000', '-', '123', '081111111111', False):
            self.assertFalse(rules.phone_key(text), text)
        self.assertEqual(rules.phone_key('0812-3456-7890'), rules.phone_key('+62 812 3456 7890'))

    def test_company_names_compare_without_their_legal_form(self):
        self.assertEqual(rules.name_key('PT. Klinik Sehat, Tbk'), rules.name_key('klinik sehat'))
        self.assertNotEqual(rules.name_key('Klinik Sehat'), rules.name_key('Klinik Sehati'))

    def test_roles_follow_the_work(self):
        sales, clerk = 'clickerp_roles.role_sales', 'clickerp_roles.role_accountant'
        self.assertEqual(rules.propose_roles({sales: 200, clerk: 12}), [sales], 'yang sesekali tidak dihitung')
        self.assertEqual(rules.propose_roles({sales: 200, clerk: 90}), [clerk, sales])
        self.assertEqual(rules.propose_roles({sales: 200}, leads=True), ['clickerp_roles.role_sales_manager'])
        self.assertEqual(rules.propose_roles({sales: 3}), [])
        self.assertEqual(rules.propose_roles({}), [])
        self.assertEqual(rules.propose_roles({}, job='Staff Gudang & Logistik'), ['clickerp_roles.role_warehouse'])
        self.assertEqual(rules.propose_roles({sales: 50}, job='Accounting'), [sales], 'pekerjaannya lebih dipercaya daripada jabatannya')
        self.assertEqual(rules.propose_roles({}, job='Direktur'), [], 'wewenang besar tidak pernah diusulkan sistem')

    def test_a_job_title_is_only_a_hint(self):
        said = {title: (rules.job_role(title) or '').rpartition('_')[2] for title in ('IT Staff - Operator Komputer', 'IT Staff - Internet Marketer', 'Operator Produksi', 'HR Manager', 'Programmer Staff', 'Three D Artist', 'Purchasing Staff', 'Tax Officer', 'SEO Analyst')}
        self.assertEqual(said, {'IT Staff - Operator Komputer': '', 'IT Staff - Internet Marketer': 'sales', 'Operator Produksi': 'production', 'HR Manager': 'hr', 'Programmer Staff': '', 'Three D Artist': '', 'Purchasing Staff': 'supply', 'Tax Officer': 'accountant', 'SEO Analyst': 'sales'})

    def test_scrambled_letters_are_repaired_only_when_certain(self):
        for broken, good in (('0.2Î¼M', '0.2μM'), ('Â±71.5', '±71.5'), ('F-5 â€“ 0-5000', 'F-5 – 0-5000'), ('+170Â°C', '+170°C'), ('ZÃ¼rich', 'Zürich')):
            self.assertEqual(rules.repaired(broken), good)
        for fine in ('5°C', 'Ø 20 mm ±2', 'Crème brûlée', '温度計', 'â°C', '', False):
            self.assertEqual(rules.repaired(fine), fine)

    def test_only_suspicious_groups_with_transactions(self):
        people = [(1, 1, {'e:a'}), (2, 2, {'e:a', 't:9'}), (3, 3, {'t:9'}), (4, 1, {'e:b'}), (5, 1, {'e:b'}), (6, 6, {'e:c'}), (7, 7, {'e:c'})]
        self.assertEqual(rules.same_groups(people, {1}), [((1, 2), {'e:a'})], 'satu perusahaan boleh berbagi email; tanpa transaksi tidak ditanyakan')
        crowd = [(number, number, {'e:info'}) for number in range(1, 9)]
        self.assertEqual(rules.same_groups(crowd, {1}), [], 'alamat umum bukan tanda perusahaan yang sama')

    def test_provinces_by_their_common_name(self):
        self.assertEqual(rules.place_key('DKI Jakarta'), rules.place_key('Jakarta'))
        self.assertEqual(rules.place_key('Daerah Istimewa Yogyakarta'), rules.place_key('Yogyakarta'))
        self.assertEqual(rules.place_key('Sumatera Utara'), rules.place_key('Sumatra Utara'))
        self.assertNotEqual(rules.place_key('Jawa Barat'), rules.place_key('Jawa Tengah'))

    def test_a_name_is_ready_to_print(self):
        self.assertEqual([rules.person_name(text) for text in ('Ibu  Husnul,', ' PT. Maju Jaya, Tbk. ', None, 'dr. Sari (Lab)')], ['Ibu Husnul', 'PT. Maju Jaya, Tbk.', '', 'dr. Sari (Lab)'])

    def test_old_letters_become_simple_ones(self):
        old = ('<p><t t-set="doc_name" t-value="1"></t>Yth. NAMA CUSTOMER,</p><p>Penawaran <t t-if="ctx.get(\'proforma\')">Pro forma</t><t t-else=""><b t-out="object.name or \'\'">S1</b> senilai <t t-out="format_amount(object.amount_total, object.currency_id) or \'\'">$ 10</t></t> untuk '
               '<t t-out="object.partner_id.name"></t>.</p><p>Salam,<br>Dimas &amp; tim</p>')
        self.assertEqual(letters.letter(old), '<p>Yth. {{nama}},</p><p>Penawaran {{nomor}} senilai {{total}} untuk {{nama}}.</p><p>Salam,<br>Dimas &amp; tim</p>')
        self.assertEqual(letters.plain("{{ object.company_id.name }} {{ object.state in ('draft', 'sent') and 'Q' or 'O' }} (Ref {{ object.name or 'n/a' }})"), '{{perusahaan}} Penawaran (Ref {{nomor}})')
        self.assertEqual((letters.opens_politely('<p>Dear Bapak,</p>'), letters.opens_politely('<p>Best Regards,<br>Dimas</p>')), (True, False))
        for strange in ('<t t-foreach="object.order_line" t-as="l">x</t>', '<t t-if="object.amount_total > 5">x</t>', '<t t-out="object.rahasia"/>'):
            with self.assertRaises(letters.Unknown):
                letters.letter(strange)

    def test_the_next_number_continues(self):
        old = ['P/25/00333', 'P/26/00541', 'P/26/00542', 'P00295', 'New', None]
        self.assertEqual(rules.last_number('P/%(y)s/', False, old), 542)
        self.assertEqual(rules.last_number('P', '', old), 295)
        quotes = ['SM.10189/QUO/12/2022', 'SM.5723/QUO/12/2026', 'SM.5721/QUO/12/2026-Rev.01', 'SM.0347/QUO/01/2026', 'SM.9999/INV/12/2026']
        self.assertEqual(rules.last_number('SM.', '/QUO/%(month)s/%(year)s', quotes), 5723, 'hanya tahun terbaru')
        self.assertEqual(rules.last_number('SM.', '/QUO/%(month)s/%(year)s', ['SO/1']), 0)

    def test_empty_html(self):
        self.assertEqual(rules.html_or_empty('<p><br></p>&nbsp;'), '')
        self.assertEqual(rules.html_or_empty('<p>Kirim pagi</p>'), '<p>Kirim pagi</p>')
