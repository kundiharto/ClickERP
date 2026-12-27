import base64

from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged

from .test_shopfloor import ShopFloorCommon

PIXEL = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='


@tagged('post_install', '-at_install', 'clickerp_mrp_shopfloor')
class TestShopFloorMaintenance(ShopFloorCommon):
    """Minta Perawatan: satu simpan menghasilkan satu permintaan dan, bila perlu, satu hambatan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.team = cls.env['maintenance.team'].create({'name': 'Tim Perawatan Uji'})
        cls.machine = cls.env['maintenance.equipment'].create({'name': 'Mesin Bor Uji', 'workcenter_id': cls.wc.id, 'maintenance_team_id': cls.team.id})
        cls.operators = [new_test_user(cls.env, 'sf_supervisor', 'base.group_user,mrp.group_mrp_user'),
                         new_test_user(cls.env, 'sf_manajer', 'base.group_user,mrp.group_mrp_manager')]

    def _requests(self):
        return self.env['maintenance.request'].search([('equipment_id', '=', self.machine.id)])

    def _blocks(self):
        return self.env['mrp.workcenter.productivity'].search([('workcenter_id', '=', self.wc.id), ('loss_id.loss_type', '!=', 'productive')])

    def test_one_save_makes_one_request_and_one_block(self):
        work = self.wo.with_user(self.operators[0])
        self.assertEqual([e['name'] for e in work.sf_maintenance_options()['equipment']], ['Mesin Bor Uji'])
        result = work.sf_request_maintenance('Bor macet', self.machine.id, True, PIXEL, 'bor.png')
        request = self._requests()
        self.assertEqual((len(request), len(self._blocks())), (1, 1))
        self.assertEqual((result['existing'], result['blocked'], request.owner_user_id, request.workcenter_id), (False, True, self.operators[0], self.wc))
        self.assertIn('Bor macet', request.description)
        self.assertEqual(request.message_ids.attachment_ids.raw.content, base64.b64decode(PIXEL))
        self.assertEqual(self.wc.working_state, 'blocked')
        self.assertIn('Bor macet', self.wo.blocked_reason)
        self.assertTrue(self.mo.message_ids.filtered(lambda m: request.name in (m.body or '') and 'diblokir' in m.body))

    def test_repeat_adds_note_instead_of_second_request(self):
        first, second = (self.wo.with_user(user) for user in self.operators)
        first.sf_request_maintenance('Bor macet', self.machine.id, True)
        self.assertEqual(second.sf_maintenance_options()['equipment'][0]['open'], self._requests().name)
        result = second.sf_request_maintenance('Sekarang berasap', self.machine.id, True)
        self.assertEqual((result['existing'], result['blocked'], len(self._requests()), len(self._blocks())), (True, False, 1, 1))
        self.assertTrue(self._requests().message_ids.filtered(lambda m: 'berasap' in (m.body or '')))
        self._requests().state = 'done'
        self.assertFalse(second.sf_request_maintenance('Rusak lagi', self.machine.id)['existing'], 'permintaan yang selesai tidak dipakai lagi')

    def test_work_center_without_equipment_can_still_ask(self):
        self.machine.workcenter_id = False
        for user in self.operators:
            result = self.wo.with_user(user).sf_request_maintenance('Lampu mati')
        request = self.env['maintenance.request'].browse(result['id'])
        self.assertEqual((request.equipment_id.id, request.workcenter_id, result['existing']), (False, self.wc, True))
        self.assertFalse(self._blocks())
        with self.assertRaises(UserError):
            self.wo.sf_request_maintenance('Alat pusat kerja lain', self.machine.id)

    def test_views(self):
        for model in ('maintenance.equipment', 'maintenance.request'):
            self.env[model].get_views([(False, 'form')])
