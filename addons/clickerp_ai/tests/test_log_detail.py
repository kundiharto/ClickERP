from odoo.exceptions import AccessError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models.ai_tools import run_tool


@tagged('post_install', '-at_install', 'clickerp_ai')
class TestLogDetail(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        base = [cls.env.ref('base.group_user').id, cls.env.ref('base.group_partner_manager').id]
        cls.owner, cls.admin = (cls.env['res.users'].create({'name': name, 'login': login, 'group_ids': [(6, 0, base + extra)]}) for name, login, extra in (
            ('Pemilik Usulan', 'pemilik.log', []), ('Admin Log', 'admin.log', [cls.env.ref('base.group_system').id])))
        cls.partner = cls.env['res.partner'].create({'name': 'Kontak Diubah'})

    def _decided(self, act='action_approve', **values):
        """Usulan mengubah kontak yang sudah diputuskan pemiliknya; mengembalikan baris log keputusannya."""
        conv = self.env['clickerp.ai.conversation'].with_user(self.owner).create({'name': 'Judul pribadi'})
        text, err = run_tool(self.env(user=self.owner), conv, 'propose_update', {
            'model': 'res.partner', 'ids': [self.partner.id], 'values': values or {'city': 'Bandung'}, 'reason': 'pindah kota'}, 'tu_log')
        self.assertFalse(err, text)
        action = self.env['clickerp.ai.action'].search([('conversation_id', '=', conv.id)])
        getattr(action.with_user(self.owner), act)()
        return self.env['clickerp.ai.log'].with_user(self.admin).search([('conversation_id', '=', conv.id), ('kind', 'like', 'action_')], order='id desc')

    def test_admin_reads_what_was_decided(self):
        decided, proposed = self._decided()
        for log in (decided, proposed):
            with self.subTest(kind=log.kind):
                self.assertIn('Kontak Diubah', log.detail_html)
                self.assertIn('Bandung', log.detail_html)
                self.assertIn('pindah kota', log.proposal)

    def test_line_has_a_readable_name(self):
        self.assertEqual(self._decided()[0].display_name, 'Usulan disetujui')

    def test_rejected_is_readable_too(self):
        self.assertIn('Bandung', self._decided('action_reject')[0].detail_html)

    def test_admin_opens_the_document(self):
        action = self._decided()[0].action_open_document()
        self.assertEqual((action['res_model'], action['res_id']), ('res.partner', self.partner.id))

    def test_proposal_itself_stays_with_its_owner(self):
        log = self._decided()[0]
        proposal = self.env['clickerp.ai.action'].search([('conversation_id', '=', log.sudo().conversation_id.id)])
        with self.assertRaises(AccessError):
            proposal.with_user(self.admin).read(['values'])
        with self.assertRaises(AccessError):
            proposal.with_user(self.admin).action_reject()

    def test_private_title_is_not_shown(self):
        with Form(self._decided()[0]) as form:
            self.assertNotIn('conversation_id', form._view['fields'])

    def test_content_follows_the_readers_rights(self):
        log = self._decided()[0]
        self.env['ir.access'].create({'name': 'uji', 'model_id': self.env['ir.model']._get_id('res.partner'), 'operation': 'r', 'domain': f"[('id', '!=', {self.partner.id})]"})
        log.invalidate_recordset()
        self.assertNotIn('Bandung', log.detail_html)
        self.assertNotIn('Kontak Diubah', log.detail_html)
        self.assertIn('Pemilik Usulan', log.detail_html, 'disebutkan kepada siapa bertanya')
        self.assertFalse(log.can_open)

    def test_hidden_field_stays_hidden(self):
        log = self._decided()[0]
        self.patch(type(self.env['res.partner'])._fields['city'], 'groups', 'base.group_no_one,!base.group_system')
        log.invalidate_recordset()
        self.assertNotIn('Bandung', log.detail_html)

    def test_deleted_conversation_is_explained(self):
        log = self._decided()[0]
        log.sudo().conversation_id.unlink()
        log.invalidate_recordset()
        self.assertIn('dihapus', log.detail_html)

    def test_other_lines_have_no_detail(self):
        log = self.env['clickerp.ai.log'].sudo().create({'kind': 'tool_read', 'tool': 'search_records', 'user_id': self.owner.id})
        self.assertFalse(log.with_user(self.admin).detail_html)
