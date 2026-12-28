from odoo.tests import tagged

from .test_inquiry import InquiryCommon


@tagged('post_install', '-at_install')
class TestLeadMerge(InquiryCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = cls.env['res.users'].create({
            'name': 'Manajer Penjualan Uji', 'login': 'manajer.gabung.uji',
            'group_ids': [(6, 0, [cls.env.ref('sales_team.group_sale_manager').id, cls.env.ref('clickerp_pi_core.group_pi_sales').id])]})

    def test_inquiries_follow_the_remaining_lead(self):
        first, second = (self.customer_inquiry([{'name': name}]) for name in ('alat a', 'alat b'))
        leads = (first | second).lead_id
        self.assertEqual(len(leads), 2)
        merged = leads.with_user(self.manager).merge_opportunity()
        self.env.flush_all()
        self.assertEqual(leads.exists(), merged)
        self.assertEqual((first | second).lead_id, merged)
        self.assertEqual(merged.pi_inquiry_count, 2)

    def test_salesperson_without_inquiry_rights_can_still_merge(self):
        inquiry, other = self.customer_inquiry([{'name': 'alat a'}]), self.customer_inquiry([{'name': 'alat b'}])
        clerk = self.env['res.users'].create({'name': 'Tanpa Inquiry', 'login': 'tanpa.inquiry.uji',
                                              'group_ids': [(6, 0, [self.env.ref('sales_team.group_sale_manager').id])]})
        merged = (inquiry | other).lead_id.with_user(clerk).merge_opportunity()
        self.env.flush_all()
        self.assertEqual((inquiry | other).lead_id, merged)
