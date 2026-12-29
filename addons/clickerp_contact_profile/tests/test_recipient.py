from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.clickerp_wa_hub.tests.common import ENV

from .common import ProfileCase


@tagged('post_install', '-at_install', 'clickerp_contact_profile')
class TestRecipient(ProfileCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.startClassPatcher(patch.dict('os.environ', ENV))
        cls.company = cls.env.company
        cls.policy = cls.env['clickerp.contact.recipient'].create({'company_id': cls.company.id})
        cls.accountant = new_test_user(cls.env, 'profil_akuntan', 'account.group_account_invoice', name='Asti', email='asti@uji.test')
        cls.ani, cls.fitri, cls.rudi = [cls.person(cls, name, role) for name, role in (('Ani', cls.buyer), ('Fitri', cls.finance), ('Rudi', cls.receiver))]
        cls.product = cls.env['product.product'].create({'name': 'Alat Uji', 'list_price': 100, 'is_storable': True})

    def order(self, partner=None, **vals):
        return self.env['sale.order'].create({'partner_id': (partner or self.alpha).id, 'user_id': self.sales.id, 'order_line': [Command.create({'product_id': self.product.id})], **vals})

    def quote_to(self, order):
        action = order.with_user(self.sales).action_quotation_send()
        return Form(self.env['mail.compose.message'].with_user(self.sales).with_context(**action['context'])).save()

    def invoice(self, partner=None):
        move = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': (partner or self.alpha).id, 'invoice_line_ids': [Command.create({'name': 'Jasa', 'price_unit': 100, 'tax_ids': False})]})
        move.action_post()
        return move

    def bill_to(self, move):
        return self.env['account.move.send.wizard'].with_user(self.accountant).with_context(active_model='account.move', active_ids=move.ids).create({}).mail_partner_ids

    def delivery(self, partner=None):
        kind = self.env['stock.picking.type'].search([('code', '=', 'outgoing'), ('company_id', '=', self.company.id)], limit=1)
        return self.env['stock.picking'].create({'partner_id': (partner or self.alpha).id, 'picking_type_id': kind.id, 'location_id': kind.default_location_src_id.id,
                                                 'location_dest_id': self.env.ref('stock.stock_location_customers').id})

    def told(self, picking):
        self.company.stock_move_email_validation = True
        before = picking.message_ids
        picking.with_user(self.keeper).with_context(mail_notify_force_send=False)._send_confirmation_email()
        return (picking.message_ids - before).partner_ids

    # ------------------------------------------------------------------ mati, persis seperti biasa
    def test_off_by_default(self):
        self.assertFalse(self.policy.by_role)
        self.assertEqual(self.quote_to(self.order()).partner_ids, self.alpha)
        self.assertEqual(self.bill_to(self.invoice()), self.alpha)
        self.assertEqual(self.told(self.delivery()), self.alpha)

    # ------------------------------------------------------------------ menyala
    def test_each_document_goes_to_its_role(self):
        self.policy.by_role = True
        self.assertEqual(self.quote_to(self.order()).partner_ids, self.ani)
        self.assertEqual(self.bill_to(self.invoice()), self.fitri)
        self.assertEqual(self.told(self.delivery()), self.rudi)

    def test_without_the_role_nothing_changes(self):
        self.policy.by_role = True
        (self.ani | self.fitri | self.rudi).contact_role_ids = False
        self.assertEqual(self.quote_to(self.order()).partner_ids, self.alpha)
        self.assertEqual(self.bill_to(self.invoice()), self.alpha)
        self.assertEqual(self.told(self.delivery()), self.alpha)

    def test_person_without_an_email_is_skipped(self):
        self.policy.by_role = True
        self.ani.email = False
        self.assertEqual(self.quote_to(self.order()).partner_ids, self.alpha)
        self.fitri.active = False
        self.assertEqual(self.bill_to(self.invoice()), self.alpha)

    def test_person_written_on_the_document_stays(self):
        self.policy.by_role = True
        teti = self.person('Teti', self.env['clickerp.contact.role'])
        self.assertEqual(self.quote_to(self.order(teti)).partner_ids, self.ani | teti)
        second = self.person('Susi', self.buyer)
        self.assertEqual(self.quote_to(self.order()).partner_ids, self.ani | second)
        self.assertEqual(self.quote_to(self.order(second)).partner_ids, second)      # sudah orang yang tepat

    def test_company_with_and_without_a_tax_number(self):
        self.policy.by_role = True
        self.assertFalse(self.alpha.is_company, 'tanpa NPWP, tanda perusahaan bawaan mati')
        self.assertEqual(self.quote_to(self.order()).partner_ids, self.ani)
        self.alpha.is_company = True
        self.assertEqual(self.quote_to(self.order()).partner_ids, self.ani)

    def test_branch_people_first(self):
        self.policy.by_role = True
        site = self.env['res.partner'].create({'name': 'Gudang Timur', 'type': 'delivery', 'parent_id': self.alpha.id})
        yoga = self.person('Yoga', self.receiver, parent=site)
        self.assertEqual(self.told(self.delivery(site)), yoga)
        self.assertEqual(self.told(self.delivery()), self.rudi)
        self.rudi.contact_role_ids = False
        self.assertEqual(self.told(self.delivery()), yoga)      # orang di cabangnya, bila di pusat tidak ada

    def test_role_choice_is_a_setting(self):
        self.policy.with_user(self.manager).write({'by_role': True, 'quotation_role_ids': [Command.set(self.finance.ids)], 'invoice_role_ids': [Command.clear()]})
        self.assertEqual(self.quote_to(self.order()).partner_ids, self.fitri)
        self.assertEqual(self.bill_to(self.invoice()), self.alpha)
        with self.assertRaises(AccessError):
            self.policy.with_user(self.sales).by_role = False

    def test_other_company_has_its_own_setting(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Dua'})
        self.env['clickerp.contact.recipient'].create({'company_id': other.id, 'by_role': True})
        self.assertEqual(self.quote_to(self.order()).partner_ids, self.alpha)

    def test_addresses_and_address_lookup_do_not_change(self):
        before = self.alpha.address_get(['invoice', 'delivery'])
        self.policy.by_role = True
        order = self.order()
        self.assertEqual((order.partner_id, order.partner_invoice_id, order.partner_shipping_id), (self.alpha, self.alpha, self.alpha))
        self.assertEqual(self.alpha.address_get(['invoice', 'delivery']), before)
        self.quote_to(order)
        self.assertEqual((order.partner_id, order.partner_invoice_id, order.partner_shipping_id), (self.alpha, self.alpha, self.alpha))

    def test_user_choice_wins_and_link_opens(self):
        self.policy.by_role = True
        order = self.order()
        composer = self.quote_to(order)
        composer.partner_ids = self.ani | self.beta
        composer.with_context(mail_notify_force_send=False).action_send_mail()
        message = order.message_ids.filtered(lambda m: self.ani in m.partner_ids)
        self.assertEqual(message.partner_ids, self.ani | self.beta)
        groups = order._notify_get_recipients_groups(message, 'Penawaran')
        self.assertEqual(groups[0][0], f'clickerp_role_{self.ani.id}')
        self.assertIn(order.access_token, groups[0][2]['button_access']['url'])
        self.assertFalse([name for name, _m, _o in groups if name == f'clickerp_role_{self.beta.id}'])
        self.assertEqual(order.state, 'sent')

    def test_confirmed_order_and_vendor_bill_are_left_alone(self):
        self.policy.by_role = True
        order = self.order()
        order.action_confirm()
        self.assertFalse(self.env['clickerp.contact.recipient']._people(order, lambda p: True))
        bill = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': self.alpha.id})
        self.assertFalse(self.env['clickerp.contact.recipient']._people(bill, lambda p: True))

    def test_whatsapp_proposal(self):
        order, move = self.order(), self.invoice()
        self.alpha.phone = '0812 1111 2222'

        def proposed(record):
            wizard = self.env['clickerp.wa.composer'].with_user(self.sales if record == order else self.env.user).create({'res_model': record._name, 'res_id': record.id})
            data = wizard._data()
            return data['name'], data['phone'], data['variables']['nama'], data['partner']
        self.assertEqual(proposed(order), ('PT Alfa Karya', '+6281211112222', 'PT Alfa Karya', self.alpha))
        self.policy.by_role = True
        self.assertEqual(proposed(order)[0], 'PT Alfa Karya')       # Ani belum punya nomor
        self.ani.phone, self.fitri.phone = '0813 3333 4444', '0814 5555 6666'
        self.assertEqual(proposed(order), ('Ani', '+6281333334444', 'Ani', self.alpha))
        self.assertEqual(proposed(move)[:2], ('Fitri', '+6281455556666'))
        self.env['clickerp.wa.contact.preference']._get('+6281333334444', create=True).write({'transactional_opt_out': True})
        self.env.invalidate_all()
        self.assertEqual(proposed(order)[0], 'PT Alfa Karya')

    def test_settings_open_for_the_manager(self):
        action = self.env['clickerp.contact.recipient'].with_user(self.manager)._open()
        self.assertEqual(action['res_id'], self.policy.id)
