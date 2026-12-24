"""Master Merek (DK-29): satu merek satu nama, teks lama mengikuti master, dan siapa pun bisa mengusulkan tanpa berhenti bekerja."""
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged

from odoo.addons.clickerp_pi_core.tests.common import PiCommon


@tagged('post_install', '-at_install')
class TestBrand(PiCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Brand = cls.env['pi.brand']
        cls.admin = cls.env['res.users'].create({
            'name': 'Admin Produk Merek', 'login': 'uji_merek_admin', 'group_ids': [(6, 0, [
                cls.env.ref('base.group_user').id, cls.env.ref('clickerp_pi_core.group_pi_product_admin').id])]})
        cls.staff = cls.env['res.users'].create({
            'name': 'Staf Merek', 'login': 'uji_merek_staf', 'group_ids': [(6, 0, [
                cls.env.ref('base.group_user').id, cls.env.ref('clickerp_pi_core.group_pi_purchasing').id])]})
        cls.zeta = cls.Brand.with_user(cls.admin).create({'name': 'Zetalab', 'synonyms': 'Zeta Laboratories\nZLB'}).sudo()

    def product(self, **vals):
        return self.env['product.template'].create({'name': 'Alat Uji Merek', 'type': 'consu', **vals})

    # ------------------------------------------------------------------ teks lama mengikuti master
    def test_text_follows_the_master(self):
        product = self.product(pi_brand_id=self.zeta.id, pi_model='A-1')
        self.assertEqual(product.pi_brand, 'Zetalab')
        self.assertEqual(product.pi_model_key, 'zetalab|a1')
        revision = product.pi_spec_revision
        self.zeta.name = 'ZetaLab Instruments'
        self.assertEqual((product.pi_brand, product.pi_model_key), ('ZetaLab Instruments', 'zetalabinstruments|a1'))
        self.assertEqual(product.pi_spec_revision, revision, 'ganti ejaan bukan perubahan spesifikasi')
        self.assertEqual(self.Brand._find('zetalab'), self.zeta, 'nama lama tetap dikenali')
        product.pi_brand_id = False
        self.assertFalse(product.pi_brand)

    def test_text_from_import_is_linked(self):
        for text in ('ZETALAB', 'zeta-lab', 'Zeta Laboratories', 'zlb '):
            product = self.product(pi_brand=text)
            self.assertEqual((product.pi_brand_id, product.pi_brand), (self.zeta, 'Zetalab'), text)
        product.write({'pi_brand': 'Omikron'})
        self.assertEqual((product.pi_brand_id.name, product.pi_brand_id.state, product.pi_brand), ('Omikron', 'candidate', 'Omikron'))
        product.write({'pi_brand': '-'})             # bukan nama: teks dibiarkan, tidak membuat merek
        self.assertEqual((product.pi_brand, bool(product.pi_brand_id)), ('-', False))
        product.write({'pi_brand': False})
        self.assertFalse(product.pi_brand or product.pi_brand_id)

    def test_changing_brand_is_a_specification_change(self):
        product = self.product(pi_brand_id=self.zeta.id)
        revision = product.pi_spec_revision
        product.pi_brand_id = self.Brand.create({'name': 'Omikron'})
        self.assertEqual((product.pi_brand, product.pi_spec_revision), ('Omikron', revision + 1))

    def test_duplicate_product_is_still_blocked(self):
        self.product(pi_brand_id=self.zeta.id, pi_model='Q 77')
        with self.assertRaisesRegex(ValidationError, 'sudah ada'):
            self.env['product.template'].with_user(self.admin).with_context(default_pi_state='candidate').create(
                {'name': 'Kembaran', 'pi_brand_id': self.zeta.id, 'pi_model': 'q-77'})

    def test_form_shows_brand_and_keeps_text(self):
        with Form(self.env['product.template']) as form:
            form.name = 'Lewat Form'
            form.pi_brand_id = self.zeta
        self.assertEqual(form.record.pi_brand, 'Zetalab')

    # ------------------------------------------------------------------ satu merek satu nama
    def test_brand_cleared_in_the_form_stays_cleared(self):
        zeta, omik = self.zeta, self.Brand.create({'name': 'Omikron'})
        with Form(self.env['product.template']) as form:
            form.name = 'Produk Dikosongkan'
            form.pi_brand_id = zeta
            form.pi_brand_id = self.Brand
        product = form.record
        self.assertFalse(product.pi_brand_id or product.pi_brand)
        product.pi_brand_id = zeta
        with Form(product) as form:
            form.pi_brand_id = omik
            form.pi_brand_id = self.Brand
        self.assertFalse(product.pi_brand_id or product.pi_brand)

    def test_same_name_or_alias_is_refused(self):
        for vals in ({'name': 'zeta lab'}, {'name': 'ZLB'}, {'name': 'Lain', 'synonyms': 'Zetalab'}):
            with self.assertRaisesRegex(ValidationError, 'Zetalab'):
                self.Brand.with_user(self.admin).create(vals)
        self.zeta.active = False
        with self.assertRaises(ValidationError):
            self.Brand.with_user(self.admin).create({'name': 'Zetalab'})

    def test_search_finds_aliases(self):
        found = self.Brand.name_search('Zeta Lab')
        self.assertIn(self.zeta.id, [r[0] for r in found])
        self.assertIn(self.zeta.id, [r[0] for r in self.Brand.name_search('zlb')])

    # ------------------------------------------------------------------ usulan
    def test_staff_brand_is_a_proposal_that_works_right_away(self):
        Brand = self.Brand.with_user(self.staff)
        brand = Brand.browse(Brand.name_create('Omikron')[0])
        self.assertEqual((brand.state, brand.proposed_by), ('candidate', self.staff))
        self.assertEqual(self.product(pi_brand_id=brand.id).pi_brand, 'Omikron')
        self.assertEqual(Brand.name_create('OMIKRON')[0], brand.id, 'nama yang sama tidak dibuat dua kali')
        self.assertEqual(Brand.name_create('zlb')[0], self.zeta.id)
        with self.assertRaisesRegex(ValidationError, 'Zetalab'):    # klien web lalu membuka form lengkap
            Brand.name_create('Zetalabb')
        twin = Brand.create({'name': 'Zetalabb'})
        self.assertIn(self.zeta, twin.similar_ids)
        self.assertEqual(Brand.create({'name': 'Kuasa', 'state': 'active'}).state, 'candidate', 'status tidak bisa dipilih sendiri')

    def test_only_product_admin_decides(self):
        brand = self.Brand.with_user(self.staff).create({'name': 'Omikron'})
        for action in ('action_approve', 'action_reject', 'action_open_merge'):
            with self.assertRaises(AccessError):
                getattr(brand, action)()
        with self.assertRaises(AccessError):
            brand.write({'state': 'active'})
        brand.synonyms = 'OMK'                                       # usulannya sendiri masih boleh dilengkapi
        with self.assertRaises(AccessError):
            self.zeta.with_user(self.staff).write({'name': 'Diubah'})
        brand.with_user(self.admin).action_approve()
        self.assertEqual((brand.state, brand.decided_by), ('active', self.admin))
        with self.assertRaises(AccessError):
            brand.with_user(self.staff).write({'synonyms': 'X'})

    def test_reject_needs_reason_and_no_products(self):
        brand = self.Brand.with_user(self.staff).create({'name': 'Omikron'}).with_user(self.admin)
        product = self.product(pi_brand_id=brand.id)
        with self.assertRaisesRegex(UserError, 'Catatan'):
            brand.action_reject()
        brand.decision_note = 'Salah ketik'
        with self.assertRaisesRegex(UserError, '1 produk'):
            brand.action_reject()
        product.pi_brand_id = False
        brand.action_reject()
        self.assertEqual((brand.state, brand.active), ('rejected', False))
        self.assertTrue(self.Brand.create({'name': 'Omikron'}), 'nama yang ditolak boleh diusulkan lagi')

    def test_discontinued(self):
        self.zeta.with_user(self.admin).action_discontinue()
        self.assertEqual(self.zeta.state, 'discontinued')
        self.assertEqual(self.product(pi_brand='zlb').pi_brand_id, self.zeta)
        self.zeta.with_user(self.admin).action_approve()
        self.assertEqual(self.zeta.state, 'active')

    # ------------------------------------------------------------------ penggabungan
    def test_merge(self):
        twin = self.Brand.create({'name': 'Zetalab Co', 'synonyms': 'ZCo', 'country_id': self.env.ref('base.de').id})
        older = self.Brand.create({'name': 'Zetatron'})
        self.wizard(older, twin).action_merge()
        products = self.product(pi_brand_id=twin.id) | self.product(pi_brand_id=twin.id, active=False)
        revisions = products.mapped('pi_spec_revision')
        wizard = self.wizard(twin | self.zeta, self.zeta)
        self.assertEqual(wizard.product_count, 2)
        wizard.action_merge()
        self.assertEqual(products.mapped('pi_brand_id'), self.zeta)
        self.assertEqual(set(products.mapped('pi_brand')), {'Zetalab'})
        self.assertEqual(products.mapped('pi_spec_revision'), revisions)
        self.assertEqual((twin.active, twin.state, twin.merged_into_id, older.merged_into_id), (False, 'merged', self.zeta, self.zeta))
        for word in ('Zetalab Co', 'zco', 'Zetatron'):
            self.assertEqual(self.Brand._find(word), self.zeta, word)
        self.assertEqual(self.zeta.country_id, self.env.ref('base.de'))
        self.assertTrue(self.zeta.message_ids)
        with self.assertRaises(UserError):
            twin.active = True
        with self.assertRaises(UserError):
            self.wizard(self.zeta, twin).action_merge()

    def wizard(self, brands, target):
        return self.env['pi.brand.merge'].with_user(self.admin).create({'brand_ids': [(6, 0, brands.ids)], 'target_id': target.id})

    def test_merge_into_a_proposal_approves_it(self):
        target = self.Brand.with_user(self.staff).create({'name': 'Omikron'})
        self.wizard(self.zeta, target).action_merge()
        self.assertEqual(target.state, 'active')

    def test_merge_suggests_the_most_used(self):
        twin = self.Brand.create({'name': 'Zetalabb'})
        self.product(pi_brand_id=self.zeta.id)
        action = (twin | self.zeta).with_user(self.admin).action_open_merge()
        wizard = Form(self.env['pi.brand.merge'].with_user(self.admin).with_context(**action['context']))
        self.assertEqual(wizard.target_id, self.zeta)

    def test_staff_cannot_merge(self):
        with self.assertRaises(AccessError):
            self.env['pi.brand.merge'].with_user(self.staff).create({'brand_ids': [(6, 0, self.zeta.ids)]})

    # ------------------------------------------------------------------ migrasi
    def test_migration_is_repeatable(self):
        products = self.env['product.template'].create([{'name': f'Migrasi {i}', 'type': 'consu'} for i in range(6)])
        texts = ['Omikron', 'OMIKRON', 'Omikron', 'Z L B', '-', None]
        self.env.flush_all()
        for product, text in zip(products, texts):                   # keadaan sebelum ada master
            self.env.cr.execute('UPDATE product_template SET pi_brand = %s, pi_brand_id = NULL WHERE id = %s', (text, product.id))
        self.env.invalidate_all()
        revisions = products.mapped('pi_spec_revision')
        self.Brand._link_existing_text()
        omikron = self.Brand._find('omikron')
        self.assertEqual((omikron.name, omikron.state), ('Omikron', 'active'), 'ejaan yang paling sering dipakai')
        self.assertEqual([p.pi_brand_id for p in products], [omikron, omikron, omikron, self.zeta, self.Brand, self.Brand])
        self.assertEqual([p.pi_brand for p in products], ['Omikron', 'Omikron', 'Omikron', 'Zetalab', '-', False])
        self.assertEqual(products.mapped('pi_spec_revision'), revisions)
        count = self.Brand.with_context(active_test=False).search_count([])
        self.Brand._link_existing_text()
        self.assertEqual(self.Brand.with_context(active_test=False).search_count([]), count)

    # ------------------------------------------------------------------ pemakai lain
    def test_other_modules_understand_aliases(self):
        product = self.product(pi_brand_id=self.zeta.id, pi_model='QX-900')
        self.assertEqual(product._pi_brand_keys(), {'zetalab', 'zetalaboratories', 'zlb'})
        if 'pi.matching.service' in self.env:
            found = self.env['pi.matching.service'].find_matches('butuh ZLB QX 900 dua unit')
            self.assertEqual((found[0]['product'], found[0]['score']), (product, 88))
        if 'pi.pricing.profile' in self.env:
            profile = self.env['pi.pricing.profile'].create({'name': 'Khusus ZLB', 'brand': 'Zeta Laboratories'})
            self.assertEqual(self.env['pi.pricing.profile']._resolve(product, self.env.company), profile)
            profile.brand = '-'                                      # tanda saja bukan "semua merek"
            self.assertNotEqual(self.env['pi.pricing.profile']._resolve(product, self.env.company), profile)
