from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import DossierCommon


@tagged('post_install', '-at_install', 'clickerp_pi_dossier')
class TestRelation(DossierCommon):

    def rel(self, a, b, kind, user=None):
        return self.env['pi.product.relation'].with_user(user or self.buyer).create({'from_tmpl_id': a.id, 'to_tmpl_id': b.id, 'type': kind})

    def test_product_cannot_relate_to_itself(self):
        a = self.make_product('A')
        for kind in ('accessory', 'alternative', 'spare_part', 'compatible'):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                self.rel(a, a, kind)

    def test_directed_cycles_are_blocked(self):
        a, b, c = self.make_product('A'), self.make_product('B'), self.make_product('C')
        self.rel(a, b, 'accessory')
        self.rel(b, c, 'spare_part')
        with self.assertRaises(ValidationError, msg='A→B→C→A berputar'), self.env.cr.savepoint():
            self.rel(c, a, 'consumable')
        with self.assertRaises(ValidationError, msg='B tidak boleh menjadi aksesori dari A sekaligus sebaliknya'), self.env.cr.savepoint():
            self.rel(b, a, 'accessory')
        self.rel(a, c, 'accessory')   # jalur ganda tanpa lingkaran sah

    def test_symmetric_pairs_are_not_duplicated(self):
        a, b = self.make_product('A'), self.make_product('B')
        self.rel(a, b, 'alternative')
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.rel(b, a, 'alternative')
        self.rel(b, a, 'complementary')  # jenis berbeda boleh
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            self.rel(a, b, 'alternative')

    def test_sales_cannot_edit_relations(self):
        a, b = self.make_product('A'), self.make_product('B')
        relation = self.rel(a, b, 'accessory')
        self.assertEqual(relation.with_user(self.sales).to_tmpl_id, b)
        with self.assertRaises(Exception):
            self.rel(b, a, 'compatible', user=self.sales)

    def test_counts_cover_both_directions(self):
        a, b = self.make_product('A'), self.make_product('B')
        self.rel(a, b, 'accessory')
        self.assertEqual((a.pi_relation_count, b.pi_relation_count), (1, 1))
