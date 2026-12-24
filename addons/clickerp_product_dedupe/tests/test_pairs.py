from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestPairs(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, no_reset_password=True))
        cls.Pair = cls.env['product.duplicate.pair']
        cls.manager = new_test_user(cls.env, 'ganda_manajer', 'base.group_user,clickerp_product_dedupe.group_product_dedupe_manager')
        cls.staff = new_test_user(cls.env, 'ganda_staf', 'base.group_user')
        cls.a, cls.b = cls.env['product.template'].create([{'name': 'Zirkonator Kvartal 77'}, {'name': 'zirkonator  kvartal-77'}])

    def pair(self):
        return self.Pair.search([('a_id', '=', self.a.id), ('b_id', '=', self.b.id)])

    def test_scan_and_review(self):
        self.Pair.with_user(self.manager).action_scan_now()
        pair = self.pair()
        self.assertEqual((pair.status, pair.match_label), ('pending', 'Nama'))
        self.Pair._scan()
        self.assertEqual(len(self.pair()), 1, 'pemindaian ulang tidak menggandakan')
        pair.with_user(self.manager).action_not_duplicate()
        self.Pair._scan()
        self.assertEqual((pair.status, pair.reviewed_by), ('ignored', self.manager))
        pair.with_user(self.manager).action_reopen()
        self.b.name = 'Barang Lain Sama Sekali'
        self.Pair._scan()
        self.assertEqual(pair.status, 'resolved', 'data yang sudah diperbaiki keluar dari antrean')
        self.b.name = self.a.name
        self.Pair._scan()
        self.assertEqual(pair.status, 'pending')

    def test_rights(self):
        self.Pair._scan()
        for call in (lambda: self.Pair.with_user(self.staff).search([]), lambda: self.Pair.with_user(self.staff).action_scan_now(),
                     lambda: (self.a | self.b).with_user(self.staff).action_dedupe_merge()):
            with self.assertRaises(AccessError):
                call()
        with self.assertRaises(AccessError):
            self.pair().with_user(self.manager).write({'status': 'merged'})
        with self.assertRaises(UserError):
            self.a.with_user(self.manager).action_dedupe_merge()

    def test_category_scan_and_merge(self):
        Category = self.env['product.category']
        keep, twin = Category.create([{'name': 'Kvartalika Uji'}, {'name': 'kvartalika uji'}])
        child = Category.create({'name': 'Anak Kvartal', 'parent_id': twin.id})
        self.a.categ_id = keep
        self.b.categ_id = twin
        rule = 'pi.pricing.rule' in self.env and self.env['pi.pricing.rule'].create({
            'name': 'Aturan Kvartal', 'conditions_json': '{"product_category_ids": [%d]}' % twin.id})
        Pair = self.env['product.category.duplicate.pair']
        Pair._scan()
        pair = Pair.search([('a_id', '=', keep.id), ('b_id', '=', twin.id)])
        wizard = self.env['clickerp.merge.wizard'].browse(pair.with_user(self.manager).action_merge()['res_id']).with_user(self.manager)
        self.assertEqual((wizard.keep, wizard.blocker), ('a', False))
        wizard.action_merge()
        self.assertEqual((self.b.categ_id, child.parent_id, twin.active, twin.merged_into_id, pair.status), (keep, keep, False, keep, 'merged'))
        self.assertNotIn(twin, Category.search([]))
        if rule:
            self.assertIn(f'[{keep.id}]', rule.conditions_json, 'aturan harga mengikuti kategori yang dipertahankan')
        log = self.env['clickerp.merge.log'].search([('loser_ref', '=', twin.id), ('kind', '=', 'category')])
        self.assertEqual(log.user_id, self.manager)
        self.assertIn(self.b.name, log.moved)

    def test_category_with_other_accounting_is_blocked(self):
        keep, twin = self.env['product.category'].create([{'name': 'Kvartalika Biaya'}, {'name': 'Kvartalika Biaya'}])
        twin.property_cost_method = 'average' if keep.property_cost_method != 'average' else 'standard'
        blockers = self.env['clickerp.category.merge']._blockers(keep, twin)
        self.assertIn('pembukuannya berbeda', ' '.join(blockers))
        child = self.env['product.category'].create({'name': 'Kvartalika Biaya', 'parent_id': keep.id})
        self.assertIn('di dalam yang lain', ' '.join(self.env['clickerp.category.merge']._blockers(keep, child)))
