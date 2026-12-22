from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestContactLink(TransactionCase):

    def test_pengaitan_otomatis_dijelaskan(self):
        partner = self.env['res.partner'].create({'name': 'PT Kait Otomatis', 'email': 'beli@kaitotomatis.test', 'is_company': True})
        inquiry = self.env['pi.inquiry'].create(
            {'origin': 'customer', 'customer_name': 'Kait Otomatis', 'email_from': 'beli@kaitotomatis.test'})
        self.assertEqual(inquiry.partner_id, partner)
        self.assertTrue(any('dikaitkan otomatis' in (m.body or '') for m in inquiry.message_ids))

    def test_pita_keyakinan(self):
        Match = self.env['pi.inquiry.match']
        self.assertEqual([Match.new({'score': s}).confidence for s in (100, 70, 30)], ['high', 'medium', 'low'])
