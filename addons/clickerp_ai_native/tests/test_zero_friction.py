from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models import ai_tools
from ..models.agent import execute_step


@tagged('post_install', '-at_install', 'clickerp_ai_native', 'zf1')
class TestOneExecutor(TransactionCase):
    """Larangan tulis AI juga berlaku pada langkah paket saat dijalankan, bukan hanya saat diusulkan (ZF-006)."""

    def test_denied_fields_refused_when_step_runs(self):
        partner = self.env['res.partner'].create({'name': 'Langkah ZF'})
        old = ai_tools.WRITE_DENIED_FIELDS.get('res.partner')
        ai_tools.WRITE_DENIED_FIELDS['res.partner'] = {'comment'}
        self.addCleanup(lambda: ai_tools.WRITE_DENIED_FIELDS.pop('res.partner') if old is None else ai_tools.WRITE_DENIED_FIELDS.update({'res.partner': old}))
        with self.assertRaises(UserError):
            execute_step(self.env, {'kind': 'write', 'model': 'res.partner', 'res_ids': partner.ids, 'values': {'comment': 'x'}})
        execute_step(self.env, {'kind': 'write', 'model': 'res.partner', 'res_ids': partner.ids, 'values': {'name': 'Boleh ZF'}})
        self.assertEqual(partner.name, 'Boleh ZF')
