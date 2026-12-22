from odoo.tests import tagged

from .test_helpdesk import Common


@tagged('post_install', '-at_install', 'clickerp_helpdesk', 'zf3')
class TestTicketPreset(Common):
    def test_preset_per_customer(self):
        """Preset tiket per pelanggan, dipakai agen biasa (ZF-043)."""
        kind = self.env['clickerp.helpdesk.type'].create({'name': 'Garansi ZF3'})
        self._ticket(partner_id=self.customer.id, ticket_type_id=kind.id, priority='2').with_user(self.a1).action_zf_save_preset()
        same = self._ticket(partner_id=self.customer.id).with_user(self.a1)
        same.action_zf_apply_preset()
        self.assertEqual((same.ticket_type_id, same.priority), (kind, '2'))
