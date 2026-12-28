"""Tombol persetujuan, kabar penanggung jawab, dan saringan antrean pribadi."""
from lxml import etree

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase
from odoo.tools.safe_eval import safe_eval

GATED = ('purchase.order', 'account.batch.payment', 'hr.payslip.run', 'clickerp.eco', 'clickerp.tax.vat.period')


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestWorkQueue(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'no_reset_password': True})
        cls.staff, cls.other = (new_test_user(cls.env, login, groups='clickerp_roles.role_sales') for login in ('antrean.satu', 'antrean.dua'))

    # ------------------------------------------------------------------ persetujuan
    def test_buttons_on_every_gated_form(self):
        for model in GATED:
            with self.subTest(model=model):
                arch = etree.fromstring(self.env[model].get_view(view_type='form')['arch'])
                self.assertEqual(len(arch.xpath("//header/button[@name='action_request_approval']")), 1)
                self.assertEqual(len(arch.xpath("//div[@name='button_box']/button[@name='action_view_approval']")), 1)
        bill = etree.fromstring(self.env['account.move'].get_view(view_type='form')['arch'])
        self.assertEqual(len(bill.xpath("//button[@name='action_request_approval'][not(ancestor::header)]")), 1, 'faktur sudah punya tombolnya sendiri')

    def test_button_only_while_it_matters(self):
        order = self.env['purchase.order'].create({'partner_id': self.env['res.partner'].create({'name': 'Vendor Antrean'}).id, 'order_line': [
            (0, 0, {'product_id': self.env['product.product'].create({'name': 'Barang Antrean', 'type': 'consu'}).id, 'product_qty': 1, 'price_unit': 1000})]})
        self.assertFalse(order.approval_needed, 'gerbangnya belum aktif')
        with self.assertRaises(UserError):
            order.action_view_approval()
        gate = self.env.ref('clickerp_roles.gate_purchase')
        gate.category_id.approver_ids = [(5, 0, 0), (0, 0, {'user_id': self.env.ref('base.user_admin').id})]
        gate.active = True
        order.invalidate_recordset()
        self.assertTrue(order.approval_needed)
        request = order.action_request_approval()['res_id']
        self.assertEqual(order.action_view_approval()['res_id'], request)
        order.button_cancel()
        order.invalidate_recordset()
        self.assertFalse(order.approval_needed)

    # ------------------------------------------------------------------ penanggung jawab
    def told(self, record, user):
        return self.env['mail.message'].sudo().search_count([('model', '=', record._name), ('res_id', '=', record.id), ('partner_ids', 'in', user.partner_id.ids), ('message_type', '=', 'user_notification')])

    def test_new_owner_is_told_once(self):
        inquiry = self.env['pi.inquiry'].create({'partner_id': self.env['res.partner'].create({'name': 'Pelanggan Antrean'}).id, 'owner_id': self.staff.id})
        self.assertEqual(self.told(inquiry, self.staff), 1)
        inquiry.owner_id = self.other
        self.assertEqual(self.told(inquiry, self.other), 1)
        self.assertIn(self.other.partner_id, inquiry.message_partner_ids)
        third = inquiry.copy({'owner_id': self.staff.id})
        (inquiry | third).write({'owner_id': self.other.id, 'state': 'analyzing'})
        self.assertEqual((inquiry | third).mapped('state'), ['analyzing', 'analyzing'])
        self.assertEqual(self.told(third, self.other), 1)
        self.assertEqual(self.told(inquiry, self.other), 1, 'tidak dikabari lagi bila orangnya sama')
        inquiry.with_user(self.other).owner_id = self.other
        self.assertEqual(self.told(inquiry, self.other), 1)

    def test_other_documents_use_the_same_rule(self):
        for model in ('pi.discovery.request', 'pi.supplier.quotation', 'pi.content'):
            self.assertIn('_message_auto_subscribe_followers', dir(self.env[model]))
            self.assertEqual(self.env[model]._message_auto_subscribe_followers({'owner_id': self.staff.id}, []), [(self.staff.partner_id.id, [], 'clickerp_pi_core.message_owner_assigned')], model)

    # ------------------------------------------------------------------ saringan
    def test_filters_run(self):
        """Setiap saringan baru dijalankan sungguhan, dengan hak pengguna yang memakainya."""
        today = fields.Date.context_today(self.env['res.users'])
        for model, view, names in (('clickerp.sign.request', 'clickerp_sign.view_request_search', ('mine', 'late', 'to_sign')), ('clickerp.appointment.booking', 'clickerp_appointment.view_booking_search', ('mine', 'late')),
                                   ('clickerp.quality.check', None, ('mine', 'todo')), ('clickerp.quality.alert', None, ('mine', 'open'))):
            arch = etree.fromstring(self.env[model].get_view(self.env.ref(view).id if view else False, 'search')['arch'])
            for name in names:
                with self.subTest(model=model, name=name):
                    domain = safe_eval(arch.xpath(f"//filter[@name='{name}']")[0].get('domain'), {'uid': self.env.uid, 'context_today': lambda: today})
                    self.env[model].search(domain, limit=1)
