from odoo.tests import tagged

from .common import Form, GuardCommon


@tagged('post_install', '-at_install', 'clickerp_duplicate_guard')
class TestLead(GuardCommon):

    def lead(self, name='Pengadaan genset 100 kVA', **vals):
        return self.env['crm.lead'].create({'name': name, **vals})

    def test_same_customer_same_need_warns_while_typing(self):
        lead = self.lead(partner_id=self.contact.id)
        form = Form(self.env['crm.lead'])
        form.partner_id = self.customer
        form.name = 'Genset 100 kVA'
        self.assertEqual([i['id'] for i in form.clickerp_duplicates['items']], lead.ids)
        self.assertFalse(form.clickerp_duplicates['hold'])
        form.save()

    def test_same_email_without_customer(self):
        self.lead(email_from='beli@pelanggan-uji.test')
        self.assertTrue(self.found(self.lead('genset 100 kva', email_from='"Beli" <BELI@pelanggan-uji.test>')))

    def test_different_need_or_customer_is_not_a_duplicate(self):
        self.lead(partner_id=self.customer.id)
        self.assertFalse(self.found(self.lead('Servis kompresor', partner_id=self.customer.id)))
        self.assertFalse(self.found(self.lead('Pengadaan genset 250 kVA', partner_id=self.customer.id)))
        self.assertFalse(self.found(self.lead(partner_id=self.vendor.id)))

    def test_closed_lead_is_ignored(self):
        self.lead(partner_id=self.customer.id).action_set_lost()
        self.assertFalse(self.found(self.lead(partner_id=self.customer.id)))

    def test_lead_of_a_colleague_names_the_owner_without_a_link(self):
        first, second = (self.new_user(f'sales_ganda_{i}', 'sales_team.group_sale_salesman') for i in (1, 2))
        self.lead(partner_id=self.customer.id, user_id=first.id)
        item = self.lead(partner_id=self.customer.id, user_id=second.id).with_user(second).clickerp_duplicates['items'][0]
        self.assertFalse(item['id'])
        self.assertIn(first.name, item['info'])
        self.assertNotIn('genset', str(item).lower())


@tagged('post_install', '-at_install', 'clickerp_duplicate_guard')
class TestInquiry(GuardCommon):

    def inquiry(self, need='Anemometer Testo 425', **vals):
        if not {'partner_id', 'customer_name'} & set(vals):
            vals['partner_id'] = self.customer.id
        return self.env['pi.inquiry'].create({'origin': 'customer', **vals, 'line_ids': [(0, 0, {'name': need})]})

    def test_same_customer_same_need_warns(self):
        first = self.inquiry()
        self.assertEqual(self.found(self.inquiry('2 unit anemometer Testo 425')), [first.name])
        self.assertFalse(self.found(self.inquiry('Termometer inframerah')))

    def test_same_phone_of_a_new_customer(self):
        first = self.inquiry(customer_name='Toko Baru Uji', phone='0812-9000-1111')
        self.assertEqual(self.found(self.inquiry(customer_name='Tk. Baru', phone='+62 812 9000 1111')), [first.name])

    def test_closed_inquiry_is_ignored(self):
        self.inquiry().action_cancel()
        self.assertFalse(self.found(self.inquiry()))

    def test_leads_made_by_inquiries_are_compared_by_their_needs(self):
        self.inquiry()
        self.assertFalse(self.found(self.inquiry('Termometer inframerah').lead_id))
        self.assertTrue(self.found(self.inquiry().lead_id))
