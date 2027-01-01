from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_sale_control')
class TestPlainRequest(TransactionCase):
    """Permintaan yang tidak berasal dari penawaran tidak terganggu catatan pengajuan bersama."""

    def setUp(self):
        super().setUp()
        self.owner = new_test_user(self.env, 'pemohon_biasa', groups='base.group_user')
        self.boss = new_test_user(self.env, 'penyetuju_biasa', groups='base.group_user')
        self.category = self.env['clickerp.approval.category'].create({'name': 'Biasa', 'has_amount': 'optional', 'approver_ids': [(0, 0, {'user_id': self.boss.id})]})
        self.Request = self.env['clickerp.approval.request'].with_user(self.owner)

    def test_saved_from_the_form(self):
        """Layar mengirim semua isiannya saat rekaman baru disimpan, juga yang kosong dan tersembunyi."""
        with Form(self.Request.with_context(default_category_id=self.category.id)) as form:
            form.name, form.amount = 'Sarung tangan kerja', 900_000
        request = form.record
        self.assertEqual(request.amount, 900_000)
        other = self.Request.create({'category_id': self.category.id, 'name': 'Dari layar', 'pair_decision_note': False})
        request.action_confirm()
        self.assertEqual((request.state, other.state), ('pending', 'new'))

    def test_note_without_a_pair_is_still_refused(self):
        with self.assertRaises(UserError):
            self.Request.create({'category_id': self.category.id, 'name': 'x', 'pair_decision_note': 'Setuju'})
