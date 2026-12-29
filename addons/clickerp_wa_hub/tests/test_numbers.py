from odoo.tests import Form, tagged

from .common import WaCase


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestNumbers(WaCase):
    """Nomor WhatsApp kontak dipakai lebih dulu daripada telepon utamanya."""

    def number(self, value, use):
        return self.env['partner.alias'].create({'partner_id': self.partner.id, 'kind': 'phone', 'value': value, 'use': use})

    def composer(self, order):
        Composer = self.env['clickerp.wa.composer'].with_user(self.sales_a)
        return Composer.browse(Composer.action_open('sale.order', order.id)['res_id'])

    def test_01_marked_number_is_used(self):
        order = self._order(self.sales_a)
        self.assertEqual(self.composer(order).phone, '+6281234567890', 'tanpa nomor lain tetap telepon utamanya')
        self.number('0813 5555 0001', 'whatsapp')
        self.assertEqual(self.composer(order).phone, '+6281355550001')

    def test_02_pick_another_number(self):
        order, finance = self._order(self.sales_a), self.number('0813 5555 0002', 'finance')
        wizard = self.composer(order)
        self.assertEqual(wizard.candidate_reach_ids, finance)
        with Form(wizard) as form:
            form.reach_id = finance
        self.assertEqual(wizard.phone, '0813 5555 0002')

    def test_04_stop_from_one_number_covers_the_other(self):
        self.env['clickerp.wa.contact.preference']._get('+6281234567890', create=True).write({'transactional_opt_out': True})
        self.number('0813 5555 0004', 'whatsapp')
        self.partner.invalidate_recordset()
        self.assertEqual(self.partner.wa_stop_state, 'all')
        wizard = self.composer(self._order(self.sales_a))
        self.assertFalse(wizard.can_send)
        self.assertIn('tidak boleh dihubungi', wizard.lint)

    def test_03_stop_request_follows_the_whatsapp_number(self):
        self.number('0813 5555 0003', 'whatsapp')
        self.partner.with_user(self.sales_a).action_wa_stop()
        self.assertEqual(self.partner.wa_stop_state, 'marketing')
        preference = self.env['clickerp.wa.contact.preference'].search([('marketing_opt_out', '=', True)], order='id desc', limit=1)
        self.assertIn('81355550003', preference.phone_e164)
