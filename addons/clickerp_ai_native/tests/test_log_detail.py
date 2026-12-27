from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models.ai_tools import run_tool


@tagged('post_install', '-at_install', 'clickerp_ai_native')
class TestPlanInLog(TransactionCase):

    def _log(self):
        base = [self.env.ref('base.group_user').id, self.env.ref('base.group_partner_manager').id]
        owner, admin = (self.env['res.users'].create({'name': name, 'login': name, 'group_ids': [(6, 0, base + extra)]}) for name, extra in (
            ('pemilik.paket', []), ('admin.paket', [self.env.ref('base.group_system').id])))
        self.partners = self.env['res.partner'].create([{'name': 'Kontak Satu'}, {'name': 'Kontak Dua'}])
        conv = self.env['clickerp.ai.conversation'].with_user(owner).create({})
        text, err = run_tool(self.env(user=owner), conv, 'propose_plan', {'title': 'Rapikan', 'reason': 'uji', 'steps': [
            {'kind': 'write', 'model': 'res.partner', 'ids': [p.id], 'values': {'city': 'Bandung'}, 'reason': 'kota'} for p in self.partners]}, 'tu_paket')
        self.assertFalse(err, text)
        self.env['clickerp.ai.action'].search([('conversation_id', '=', conv.id)]).with_user(owner).action_approve()
        return self.env['clickerp.ai.log'].with_user(admin).search([('conversation_id', '=', conv.id), ('kind', '=', 'action_approved')])

    def test_steps_are_listed(self):
        log = self._log()
        self.assertIn('Kontak Satu', log.detail_html)
        self.assertIn('Kontak Dua', log.detail_html)

    def test_new_values_are_shown_before_and_after_approval(self):
        """Yang menyetujui dan yang memeriksa harus melihat nilai barunya, bukan hanya "Ubah data"."""
        self.assertIn('Bandung', self._log().detail_html)

    def test_one_unreadable_step_hides_the_plan(self):
        log = self._log()
        self.env['ir.access'].create({'name': 'uji', 'model_id': self.env['ir.model']._get_id('res.partner'), 'operation': 'r', 'domain': f"[('id', '!=', {self.partners[1].id})]"})
        log.invalidate_recordset()
        self.assertNotIn('Kontak Satu', log.detail_html)
        self.assertNotIn('Kontak Dua', log.detail_html)
