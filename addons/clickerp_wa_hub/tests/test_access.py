from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from .common import WaCase


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestThreeAxes(WaCase):
    """Kelompok 1: akses dokumen ∩ izin nomor ∩ cakupan nomor."""

    def test_own_quotation_own_number(self):
        result = self._evaluate(self.sales_a, self.order_a, self.inbox_a)
        self.assertTrue(result['allowed'], result['reasons'])
        self.assertFalse(result['on_behalf_of'])
        log = self._send(self.order_a, self.sales_a)
        self.assertEqual((log.state, log.sent_by_user_id, log.sent_via_inbox_id), ('queued', self.sales_a, self.inbox_a))

    def test_a_other_salesperson_quotation(self):
        self.assertIn(('document', 'document_access'), self._codes(self._evaluate(self.sales_a, self.order_b, self.inbox_a)))
        with self.assertRaises(AccessError):
            self._composer(self.order_b, self.sales_a)
        # Peran yang boleh membaca semua penawaran tetap tidak boleh mengirim milik orang lain.
        wide = new_test_user(self.env, 'wa_sales_wide', 'sales_team.group_sale_salesman_all_leads')
        self._map(wide)
        inbox = self._inbox('WA Wide', 'sales_user', owner_user_id=wide.id)
        self._allow(wide, inbox)
        self.assertEqual(self._codes(self._evaluate(wide, self.order_b, inbox)), {('document', 'document_owner')})
        wizard = self._composer(self.order_b, wide)
        self.assertFalse(wizard.can_send)
        self.assertIn('Budi Sales', wizard.lint)
        with self.assertRaises(UserError):
            wizard.action_send()
        self.assertFalse(self._logs(self.order_b))

    def test_b_other_number_without_delegation(self):
        self.assertEqual(self._codes(self._evaluate(self.sales_a, self.order_a, self.inbox_b)), {('inbox', 'inbox_permission')})
        # Izin biasa pada nomor orang lain (bukan delegasi) juga tidak cukup.
        self._allow(self.sales_a, self.inbox_b)
        self.assertEqual(self._codes(self._evaluate(self.sales_a, self.order_a, self.inbox_b)), {('inbox', 'inbox_not_delegated')})
        wizard = self._composer(self.order_a, self.sales_a)
        wizard.inbox_id = self.inbox_b
        with self.assertRaises(UserError):
            wizard.action_send()

    def test_c_sales_number_scope(self):
        invoice = self._invoice(self.finance)
        self._allow(self.finance, self._inbox('WA Fina', 'sales_user', owner_user_id=self.finance.id))
        inbox = self.Inbox.search([('name', '=', 'WA Fina')])
        self.assertEqual(self._codes(self._evaluate(self.finance, invoice, inbox, 'transactional')), {('scope', 'scope_document')})
        self.assertTrue(self._evaluate(self.finance, invoice, self.inbox_finance, 'transactional')['allowed'])
        hr = self.env['clickerp.wa.model.binding'].search([('res_model', '=', 'hr.applicant')])
        if hr:
            with self.assertRaises(ValidationError, msg='dokumen SDM tidak bisa masuk cakupan nomor Sales'):
                self.inbox_a.binding_ids = [(4, hr.id)]

    def test_inactive_or_unmapped(self):
        self.env['clickerp.wa.user.mapping'].search([('user_id', '=', self.sales_a.id)]).is_active = False
        self.assertIn(('inbox', 'user_unmapped'), self._codes(self._evaluate(self.sales_a, self.order_a, self.inbox_a)))
        self.inbox_b.is_active = False
        self.assertIn(('inbox', 'inbox_inactive'), self._codes(self._evaluate(self.sales_b, self.order_b, self.inbox_b)))

    def test_bulk_needs_permission_and_approval(self):
        self.assertIn(('inbox', 'bulk_permission'), self._codes(self._evaluate(self.sales_a, self.order_a, self.inbox_a, bulk=True)))
        self.Permission.search([('user_id', '=', self.sales_a.id)]).can_send_bulk = True
        self.assertTrue(self._evaluate(self.sales_a, self.order_a, self.inbox_a, bulk=True)['allowed'])
        self.inbox_a.allow_marketing = True
        self.assertEqual(self._codes(self._evaluate(self.sales_a, self.order_a, self.inbox_a, 'marketing', bulk=True)), {('scope', 'bulk_approval')})
        self.assertTrue(self._evaluate(self.sales_a, self.order_a, self.inbox_a, 'marketing', bulk=True, approved=True)['allowed'])

    def test_no_inbox_explains_why(self):
        newbie = new_test_user(self.env, 'wa_newbie', self.SALES)
        wizard = self._composer(self._order(newbie), newbie)
        self.assertFalse(wizard.can_send)
        self.assertIn('Izin nomor:', wizard.lint)


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestDualRole(WaCase):
    """Kelompok 2: CS murni hanya ringkasan; CS yang juga Sales tetap penuh (K13)."""

    def test_pure_cs_sees_summary_only(self):
        cs = new_test_user(self.env, 'wa_cs', 'clickerp_wa_hub.group_cs_summary')
        self.env.flush_all()
        rows = self.env['clickerp.document.summary'].with_user(cs).summary_for(partner_id=self.partner.id)
        self.assertIn(self.order_a.name, [r['nomor'] for r in rows])
        self.assertEqual(set(rows[0]), {'nomor', 'jenis', 'total', 'sisa', 'mata_uang', 'jatuh_tempo', 'status'})
        for method in ('read', 'write'):
            with self.assertRaises(AccessError):
                self.order_a.with_user(cs).check_access(method)
        with self.assertRaises(AccessError):
            self.order_a.with_user(cs).order_line.read(['price_unit'])
        with self.assertRaises(AccessError):
            self._composer(self.order_a, cs)

    def test_summary_needs_role(self):
        with self.assertRaises(AccessError):
            self.env['clickerp.document.summary'].with_user(self.sales_a).summary_for(partner_id=self.partner.id)

    def test_cs_and_sales_keeps_full_access(self):
        self.sales_a.group_ids += self.env.ref('clickerp_wa_hub.group_cs_summary')
        order = self.order_a.with_user(self.sales_a)
        order.order_line[0].price_unit = 1100
        self.assertEqual(order.order_line[0].price_unit, 1100)
        self.assertEqual(self._send(self.order_a, self.sales_a).sent_via_inbox_id, self.inbox_a)
        self.env.flush_all()
        self.assertTrue(self.env['clickerp.document.summary'].with_user(self.sales_a).summary_for(partner_id=self.partner.id))


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestDelegation(WaCase):
    """Kelompok 3: delegasi berbatas waktu dan pencatatan tiga kolom (K15)."""

    def setUp(self):
        super().setUp()
        # Delegasi tidak memperluas akses dokumen, jadi pengganti harus memang boleh membaca penawaran itu.
        self.sales_b.group_ids += self.env.ref('sales_team.group_sale_salesman_all_leads')

    def test_backup_sends_and_log_has_three_columns(self):
        self.assertFalse(self._evaluate(self.sales_b, self.order_a, self.inbox_a)['allowed'])
        self._delegate(self.sales_b, self.inbox_a)
        wizard = self._composer(self.order_a, self.sales_b)
        self.assertIn('atas nama Rina Sales', wizard.warning)
        self.assertEqual(wizard.candidate_inbox_ids, self.inbox_b | self.inbox_a)
        wizard.inbox_id = self.inbox_a
        wizard.action_send()
        log = self._logs(self.order_a)
        self.assertEqual((log.sent_by_user_id, log.on_behalf_of_user_id, log.sent_via_inbox_id), (self.sales_b, self.sales_a, self.inbox_a))

    def test_expired_delegation(self):
        self._delegate(self.sales_b, self.inbox_a, days=1)
        self.assertTrue(self._evaluate(self.sales_b, self.order_a, self.inbox_a)['allowed'])
        with self.later(days=2):
            self.assertFalse(self._evaluate(self.sales_b, self.order_a, self.inbox_a)['allowed'])
            self.assertFalse(self._evaluate(self.sales_b, self.order_a, self.inbox_b)['allowed'])

    def test_expiry_while_queued_cancels_message(self):
        self._delegate(self.sales_b, self.inbox_a, days=1)
        log = self._send(self.order_a, self.sales_b)
        with self.later(days=2):
            self._work()
        self.assertEqual(log.state, 'cancelled')
        self.assertFalse(self.omni.sends)

    def test_delegate_number_only_for_owner_documents(self):
        self._delegate(self.sales_b, self.inbox_a)
        self.assertEqual(self._codes(self._evaluate(self.sales_b, self.order_b, self.inbox_a)), {('inbox', 'inbox_not_delegated')})

    def test_revoke(self):
        permission = self._delegate(self.sales_b, self.inbox_a)
        permission.action_revoke()
        self.assertFalse(self._evaluate(self.sales_b, self.order_a, self.inbox_a)['allowed'])

    def test_who_may_delegate(self):
        Permission, soon = self.env['clickerp.wa.inbox.permission'], fields.Datetime.now() + timedelta(days=5)
        vals = {'user_id': self.sales_b.id, 'inbox_id': self.inbox_a.id, 'can_act_as_backup': True, 'valid_until': soon}
        granted = Permission.with_user(self.manager).create(vals)
        self.assertEqual(granted.granted_by_id, self.manager)
        for bad in ({'user_id': self.manager.id}, {'can_act_as_backup': False}, {'can_send_bulk': True}, {'inbox_id': self.inbox_finance.id}):
            with self.assertRaises(AccessError):
                Permission.with_user(self.manager).create({**vals, **bad})
        with self.assertRaises(AccessError):
            Permission.with_user(self.sales_a).create(vals)
        with self.assertRaises(ValidationError):
            Permission.create({**vals, 'valid_until': False})
        with self.assertRaises(AccessError):
            granted.with_user(self.manager).write({'can_send_bulk': True})


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestAutoSelect(WaCase):
    """Kelompok 4a: urutan nomor sendiri → delegasi → departemen."""

    def test_own_number_first(self):
        self._allow(self.sales_a, self.inbox_cs)
        wizard = self._composer(self.order_a, self.sales_a)
        self.assertEqual(wizard.inbox_id, self.inbox_a)
        self.assertFalse(wizard.warning)
        self.assertTrue(wizard.can_send, wizard.lint)

    def test_department_fallback_is_flagged(self):
        self._allow(self.sales_a, self.inbox_cs)
        self.inbox_a.is_active = False
        wizard = self._composer(self.order_a, self.sales_a)
        self.assertEqual(wizard.inbox_id, self.inbox_cs)
        self.assertIn('nomor departemen', wizard.warning)
        wizard.action_send()
        self.assertTrue(self._logs(self.order_a).fallback_warning)

    def test_delegated_number_before_department(self):
        self.sales_b.group_ids += self.env.ref('sales_team.group_sale_salesman_all_leads')
        self.inbox_b.is_active = False
        self._allow(self.sales_b, self.inbox_cs)
        self._delegate(self.sales_b, self.inbox_a)
        result = self.env['clickerp.wa.access']._resolve(self.sales_b, self.order_a, 'negotiation')
        self.assertEqual((result['tier'], result['inbox']), (2, self.inbox_a))

    def test_personal_number_needs_plan(self):
        with self.assertRaises(ValidationError):
            self.inbox_a.ownership_type = 'personal_temp'
        self.inbox_a.write({'ownership_type': 'personal_temp', 'migration_plan': 'Pindah Januari'})
        self.assertIn('nomor pribadi sementara', self._composer(self.order_a, self.sales_a).warning)
