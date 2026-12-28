from odoo import Command
from odoo.exceptions import AccessError, RedirectWarning, UserError
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .common import SourcingCommon

LEVEL = 'clickerp_pi_sourcing.unapproved_supplier_order'


@tagged('post_install', '-at_install', 'clickerp_pi_sourcing')
class TestSupplierOrder(SourcingCommon):
    """Status pemasok diperiksa saat order pembelian dikonfirmasi."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Profile = cls.env['pi.supplier.profile']
        cls.env['clickerp.approval.gate'].search([('model_id.model', '=', 'purchase.order')]).active = False
        cls.buyer.group_ids += cls.env.ref('purchase.group_purchase_user')
        cls.goods = cls.env['product.product'].create({'name': 'Pompa Sampel', 'type': 'consu'})
        cls.good_supplier = cls.env['res.partner'].create({'name': 'PT Pemasok Baik', 'is_company': True})
        cls._profile(cls.good_supplier, 'approved')

    @classmethod
    def _profile(cls, partner, state, **vals):
        profile = cls.Profile.create({'partner_id': partner.id, 'company_id': cls.company.id})
        internal(profile).write({'state': state, **vals})
        return profile

    def _order(self, partner=None, user=None):
        return self.env['purchase.order'].with_user(user or self.buyer).create({
            'partner_id': (partner or self.supplier).id,
            'order_line': [Command.create({'product_id': self.goods.id, 'product_qty': 1, 'price_unit': 100})]})

    def _level(self, level):
        self.env['ir.config_parameter'].sudo().set_str(LEVEL, level)

    # ------------------------------------------------------------------ ditangguhkan atau ditolak
    def test_suspended_supplier_is_always_refused(self):
        self._profile(self.supplier, 'suspended', state_reason='Rekening atas nama pribadi')
        self._profile(self.supplier2, 'rejected')
        for level in ('warn', 'approval', 'block'):
            self._level(level)
            for partner in (self.supplier, self.supplier2):
                order = self._order(partner)
                with self.assertRaises(UserError):
                    order.button_confirm()
                self.assertEqual(order.state, 'draft')
        order = self._order()
        self.assertEqual((order.supplier_status, order.supplier_hold), ('suspended', 'block'))
        self.assertIn('Rekening atas nama pribadi', order.supplier_note)

    def test_suspended_supplier_cannot_be_reached_another_way(self):
        profile = self._profile(self.supplier, 'suspended')
        contact = self.env['res.partner'].create({'name': 'Bagian Penjualan', 'parent_id': self.supplier.id})
        with self.assertRaises(UserError):
            self._order(contact).button_confirm()                       # kontak di bawah pemasok yang sama
        with self.assertRaises(UserError):
            self._order().write({'state': 'purchase'})                  # status diisi langsung
        with self.assertRaises(UserError):
            self.env['purchase.order'].with_user(self.buyer).create({'partner_id': self.supplier.id, 'state': 'purchase'})
        with self.assertRaises(UserError):
            self._order().sudo().button_confirm()                       # dijalankan sistem
        profile.active = False
        with self.assertRaises(UserError):
            self._order().button_confirm()                              # profilnya diarsipkan
        confirmed = self._order(self.good_supplier)
        confirmed.button_confirm()
        with self.assertRaises(UserError):
            confirmed.write({'partner_id': self.supplier.id})           # pemasok diganti sesudah dikonfirmasi

    def test_waiting_second_approval_checks_again(self):
        """Pemasok ditangguhkan selagi order menunggu persetujuan kedua."""
        profile = self._profile(self.supplier, 'approved')
        order = self._order()
        order.sudo().write({'state': 'to approve'})
        internal(profile).write({'state': 'suspended'})
        with self.assertRaises(UserError):
            order.with_user(self.manager).button_approve()

    def test_permission_while_waiting_second_approval(self):
        self._level('approval')
        order = self._order()
        order.sudo().write({'state': 'to approve'})
        with self.assertRaises(RedirectWarning):
            order.with_user(self.manager).button_approve()
        self._ask(order).approval_request_id.with_user(self.manager).action_approve()
        order.with_user(self.manager).button_approve()
        self.assertEqual(order.state, 'purchase')

    def test_changing_supplier_of_confirmed_order_has_no_dead_end(self):
        self._level('approval')
        order = self._order(self.good_supplier)
        order.button_confirm()
        with self.assertRaisesRegex(UserError, 'Batalkan ordernya'):
            order.write({'partner_id': self.supplier.id})

    def test_confirmed_order_stays_usable(self):
        profile = self._profile(self.supplier, 'approved')
        order = self._order()
        order.button_confirm()
        internal(profile).write({'state': 'suspended'})
        order.write({'note': 'Ditahan dulu'})
        self.assertFalse(order.supplier_note, 'yang sudah dikonfirmasi tidak ditandai')
        order.button_cancel()
        self.assertEqual(order.state, 'cancel')

    # ------------------------------------------------------------------ belum disetujui
    def test_approved_supplier_has_no_extra_step(self):
        for level in ('warn', 'approval', 'block'):
            self._level(level)
            order = self._order(self.good_supplier)
            self.assertEqual((order.supplier_status, order.supplier_hold, order.supplier_note), ('approved', False, False))
            order.button_confirm()
            self.assertEqual(order.state, 'purchase')

    def test_default_only_warns_and_leaves_a_trace(self):
        order = self._order()
        self.assertEqual((order.supplier_status, order.supplier_hold), ('none', 'warn'))
        self.assertIn('belum punya profil', order.supplier_note)
        order.button_confirm()
        self.assertEqual(order.state, 'purchase')
        self.assertIn('belum punya profil', ' '.join(order.message_ids.mapped('body')))
        self._profile(self.supplier2, 'draft')
        self.assertIn('belum disetujui', self._order(self.supplier2).supplier_note)

    def test_no_warning_before_profiles_are_used(self):
        """Perusahaan yang belum memakai persetujuan pemasok tidak diberi peringatan di setiap order."""
        internal(self.Profile.search([])).write({'state': 'draft'})
        order = self._order()
        self.assertFalse(order.supplier_note)
        order.button_confirm()
        self.assertNotIn('belum punya profil', ' '.join(order.message_ids.mapped('body')))
        self._level('block')
        with self.assertRaises(UserError):
            self._order().button_confirm()

    def test_block_level_refuses_unapproved(self):
        self._level('block')
        order = self._order()
        with self.assertRaisesRegex(UserError, 'belum punya profil'):
            order.button_confirm()
        self._profile(self.supplier, 'under_review')
        with self.assertRaisesRegex(UserError, 'belum disetujui'):
            self._order().button_confirm()

    def test_profile_of_another_company_does_not_count(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Lain'})
        profile = self.Profile.create({'partner_id': self.supplier.id, 'company_id': other.id})
        internal(profile).write({'state': 'approved'})
        self.assertEqual(self._order().supplier_status, 'none')

    # ------------------------------------------------------------------ izin untuk satu order
    def _ask(self, order, user=None, reason='Pelanggan sudah menunggu'):
        wizard = self.env['pi.supplier.exception.request'].with_user(user or self.buyer).create({'order_id': order.id, 'reason': reason})
        wizard.action_send()
        return self.env['pi.supplier.exception'].search([('order_id', '=', order.id)], order='id desc', limit=1)

    def test_permission_from_manager_lets_one_order_through(self):
        self._level('approval')
        order, other = self._order(), self._order()
        self.assertEqual(order.supplier_hold, 'approval')
        with self.assertRaises(RedirectWarning):
            order.button_confirm()
        permit = self._ask(order)
        self.assertEqual((permit.state, permit.submitter_id, order.supplier_hold), ('pending', self.buyer, 'pending'))
        self.assertNotIn(self.buyer, permit.approval_request_id.approver_ids.user_id)
        with self.assertRaisesRegex(UserError, 'menunggu'):
            order.button_confirm()
        with self.assertRaisesRegex(UserError, 'menunggu'):
            self._ask(order)
        permit.approval_request_id.with_user(self.manager).action_approve()
        self.assertEqual((permit.state, permit.approved_by), ('approved', self.manager))
        self.assertFalse(order.supplier_hold)
        order.button_confirm()
        self.assertEqual(order.state, 'purchase')
        with self.assertRaises(RedirectWarning):
            other.button_confirm()                                      # izinnya hanya untuk satu order

    def test_permission_ends_when_supplier_changes_or_is_suspended(self):
        self._level('approval')
        order = self._order()
        self._ask(order).approval_request_id.with_user(self.manager).action_approve()
        order.partner_id = self.supplier2
        with self.assertRaises(RedirectWarning):
            order.button_confirm()
        order.partner_id = self.supplier
        self._profile(self.supplier, 'suspended')
        with self.assertRaises(UserError):
            order.button_confirm()

    def test_refused_or_withdrawn_request_can_be_sent_again(self):
        self._level('approval')
        order = self._order()
        permit = self._ask(order)
        permit.approval_request_id.with_user(self.manager).action_refuse('Belum lengkap')
        self.assertEqual((permit.state, order.supplier_hold), ('refused', 'approval'))
        permit = self._ask(order)
        permit.approval_request_id.with_user(self.buyer).action_cancel()
        self.assertEqual((permit.state, order.supplier_hold), ('cancelled', 'approval'))
        self.assertEqual(self._ask(order).state, 'pending')

    def test_cancelled_approval_withdraws_the_permission(self):
        self._level('approval')
        order = self._order()
        permit = self._ask(order)
        permit.approval_request_id.with_user(self.manager).action_approve()
        permit.approval_request_id.with_user(self.buyer).action_cancel()
        self.assertEqual((permit.state, order.supplier_hold), ('cancelled', 'approval'))
        with self.assertRaises(RedirectWarning):
            order.button_confirm()

    def test_manager_without_superior_decides_at_once(self):
        self._level('approval')
        order = self._order(user=self.manager)
        permit = self._ask(order, user=self.manager)
        self.assertEqual((permit.state, permit.approved_by), ('approved', self.manager))
        order.button_confirm()
        self.assertEqual(order.state, 'purchase')

    def test_permission_is_not_editable(self):
        self._level('approval')
        order = self._order()
        with self.assertRaises(AccessError):
            self.env['pi.supplier.exception'].with_user(self.buyer).create({'order_id': order.id, 'partner_id': self.supplier.id, 'reason': 'x', 'state': 'approved'})
        permit = self._ask(order)
        with self.assertRaises(AccessError):
            permit.with_user(self.buyer).write({'state': 'approved'})

    # ------------------------------------------------------------------ pengaturan dan penangguhan
    def test_level_is_a_setting(self):
        Settings = self.env['pi.sourcing.settings'].with_user(self.finance)
        self.assertEqual(Settings.default_get(['unapproved_supplier_order'])['unapproved_supplier_order'], 'warn')
        Settings.create({'unapproved_supplier_order': 'block'}).action_save()
        self.assertEqual(Settings.default_get(['unapproved_supplier_order'])['unapproved_supplier_order'], 'block')
        self._level('nilai lama yang rusak')
        self.assertEqual(Settings.default_get(['unapproved_supplier_order'])['unapproved_supplier_order'], 'warn')

    def test_suspend_from_screen_asks_for_reason(self):
        profile = self._profile(self.supplier, 'approved').with_user(self.buyer)
        waiting = self._order()
        action = profile.action_open_suspend()
        dialog = Form(self.env[action['res_model']].with_user(self.buyer).with_context(action['context']))
        self.assertIn(waiting.name, dialog.open_orders)
        dialog.reason = 'Barang datang tanpa sertifikat'
        dialog.save().action_suspend()
        self.assertEqual((profile.state, profile.state_reason), ('suspended', 'Barang datang tanpa sertifikat'))
        self.assertIn('Barang datang tanpa sertifikat', waiting.supplier_note)
        with self.assertRaises(UserError):
            waiting.button_confirm()

    def test_old_reason_is_not_reused(self):
        profile = self._profile(self.supplier, 'approved', state_reason='Alasan tahun lalu').with_user(self.buyer)
        with self.assertRaisesRegex(UserError, 'Alasan'):
            profile.action_suspend()
        self.assertEqual(profile.state, 'approved')

    def test_purchase_user_without_sourcing_role(self):
        plain = new_test_user(self.env, login='beli_biasa', groups='purchase.group_purchase_user', company_id=self.company.id)
        self._profile(self.supplier, 'suspended')
        order = self._order(user=plain)
        self.assertTrue(order.supplier_note)
        with self.assertRaises(UserError):
            order.button_confirm()
