from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_planning', 'zf3')
class TestSlotPreset(TransactionCase):
    def test_preset_fills_only_empty_fields(self):
        """Preset shift (ZF-043)."""
        role, other = self.env.ref('clickerp_planning.role_cashier'), self.env.ref('clickerp_planning.role_technician')
        base = {'start_datetime': '2035-03-05 01:00:00', 'end_datetime': '2035-03-05 09:00:00'}
        Slot = self.env['clickerp.planning.slot']
        Slot.create(dict(base, role_id=role.id, allocated_percentage=50)).action_zf_save_preset()
        fresh, filled = Slot.create(base), Slot.create(dict(base, role_id=other.id))
        fresh.action_zf_apply_preset()
        filled.action_zf_apply_preset()
        self.assertEqual((fresh.role_id, fresh.allocated_percentage), (role, 50))
        self.assertEqual((filled.role_id, filled.allocated_percentage), (other, 50))
