from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from odoo.addons.clickerp_mcp.models.connection import MAX_REJECTS

from .common import McpCase


@tagged('post_install', '-at_install', 'clickerp_mcp')
class TestConnection(McpCase):

    def _auth(self, key):
        return self.env['clickerp.mcp.token']._authenticate(key)

    def test_group_is_never_automatic(self):
        self.assertFalse(self.env.ref('base.user_admin').has_group('clickerp_mcp.group_mcp_user'))
        with self.assertRaises(AccessError):
            self.connect(self.outsider)

    def test_switched_off_by_default(self):
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_mcp.enabled', False)
        with self.assertRaises(UserError):
            self.connect()

    def test_only_fingerprint_is_stored(self):
        connection, key = self.connect()
        token = connection.token_ids
        self.assertNotIn(key, str(token.read()))
        self.assertEqual(self._auth(key), connection)
        for wrong in ('', None, key[:-1], key + 'x', token.fingerprint, 'cmcp_', 'x' * 5000):
            self.assertFalse(self._auth(wrong), wrong)

    def test_key_does_not_open_other_doors(self):
        _connection, key = self.connect()
        self.assertFalse(self.env['res.users.apikeys']._check_credentials(scope='rpc', key=key))

    def test_revoke_is_immediate_and_closes_proposals(self):
        connection, key = self.connect(allow_propose=True)
        action = self.env['clickerp.ai.action'].sudo().create({
            'conversation_id': connection._get_conversation().id, 'user_id': self.user.id, 'kind': 'create', 'model': 'res.partner', 'values': {'name': 'x'}, 'summary': 'x'})
        with self.assertRaises(AccessError):
            connection.with_user(self.other).action_revoke()
        connection.with_user(self.user).action_revoke()
        self.assertFalse(self._auth(key))
        self.assertFalse(connection.token_ids)
        self.assertEqual(action.state, 'rejected')

    def test_admin_can_revoke_anyone(self):
        connection, key = self.connect()
        connection.with_user(self.env.ref('base.user_admin')).action_revoke()
        self.assertFalse(self._auth(key))

    def test_rights_are_rechecked_every_time(self):
        connection, key = self.connect()
        self.user.write({'group_ids': [(3, self.group_mcp.id)]})
        self.assertFalse(self._auth(key))
        self.user.write({'group_ids': [(4, self.group_mcp.id)]})
        self.assertTrue(self._auth(key))
        self.user.active = False
        self.assertFalse(self._auth(key))
        self.user.active = True
        connection.expires_at = fields.Datetime.now() - timedelta(seconds=1)
        self.assertFalse(self._auth(key))

    def test_users_see_only_their_own(self):
        connection, _key = self.connect()
        self.assertFalse(self.env['clickerp.mcp.connection'].with_user(self.other).search([('id', '=', connection.id)]))
        mine = connection.with_user(self.user)
        self.assertTrue(mine.scope_label)
        for write in (lambda: mine.write({'show_cost': True}), lambda: mine.write({'state': 'active'}), lambda: mine.unlink(),
                      lambda: self.env['clickerp.mcp.token'].with_user(self.user).search([]), lambda: self.env['clickerp.mcp.code'].with_user(self.user).search([])):
            with self.assertRaises(AccessError):
                write()

    def test_scope_is_required(self):
        with self.assertRaises(UserError):
            self.connect(area_sales=False)

    def test_rate_limit_counts_and_resets(self):
        connection, _key = self.connect()
        icp = self.env['ir.config_parameter'].sudo()
        icp.set_int('clickerp_mcp.per_minute', 3)
        self.env.flush_all()
        self.assertEqual([connection._touch(self.env.cr, '1.2.3.4') for _i in range(4)], ['', '', '', 'minute'])
        self.env.cr.execute("UPDATE clickerp_mcp_usage SET minute_start = minute_start - interval '2 minutes' WHERE id = %s", (connection.usage_id.id,))
        self.assertEqual(connection._touch(self.env.cr, '1.2.3.4'), '')
        icp.set_int('clickerp_mcp.per_day', 5)
        self.assertEqual(connection._touch(self.env.cr, '1.2.3.4'), 'day')
        self.env.invalidate_all()
        self.assertEqual(connection.last_ip, '1.2.3.4')

    def test_rate_limit_cannot_be_switched_off(self):
        icp = self.env['ir.config_parameter'].sudo()
        for value in (0, -5):
            icp.set_int('clickerp_mcp.per_minute', value)
            self.assertGreaterEqual(self.env['clickerp.mcp.connection']._limits()[0], 1)

    def test_paused_after_many_rejections(self):
        connection, key = self.connect()
        self.env.flush_all()
        hits = [connection._count_reject(self.env.cr, True) for _i in range(MAX_REJECTS - 1)]
        self.assertFalse(any(hits))
        connection._count_reject(self.env.cr, False)
        self.assertFalse(connection._count_reject(self.env.cr, True))
        for _i in range(MAX_REJECTS - 2):
            self.assertFalse(connection._count_reject(self.env.cr, True))
        self.assertTrue(connection._count_reject(self.env.cr, True))
        connection._pause_after_rejects()
        self.assertFalse(self._auth(key))
        connection.with_user(self.user).action_resume()
        self.assertTrue(self._auth(key))

    def test_owner_is_notified(self):
        connection, _key = self.connect()
        message = self.env['mail.message'].sudo().search([('partner_ids', 'in', self.user.partner_id.id)], order='id desc', limit=1)
        self.assertIn('tersambung', message.subject)
        self.assertIn(connection.name, message.body)

    def test_wizard_shows_key_once(self):
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_mcp.oauth_enabled', False)
        wizard = Form(self.env['clickerp.mcp.connect.wizard'].with_user(self.user)).save()
        action = wizard.action_connect()
        key = action['context']['default_secret']
        self.assertTrue(self._auth(key))
        self.assertIn(key, action['context']['default_snippet'])
        done = self.env['clickerp.mcp.connect.wizard'].with_user(self.user).with_context(**action['context']).create({})
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertNotIn(key, str(done.with_context({}).read()))
        self.env.cr.execute('SELECT row_to_json(w)::text FROM clickerp_mcp_connect_wizard w')
        self.assertNotIn(key, str(self.env.cr.fetchall()))

    def test_settings_refuse_plain_http(self):
        Settings = self.env['res.config.settings'].with_user(self.env.ref('base.user_admin'))
        for url in ('http://erp.perusahaan.com', 'erp.perusahaan.com', 'ftp://x'):
            with self.assertRaises(UserError):
                Settings.create({'clickerp_mcp_enabled': True, 'clickerp_mcp_public_url': url}).set_values()
        Settings.create({'clickerp_mcp_enabled': True, 'clickerp_mcp_public_url': 'http://localhost:8069/'}).set_values()
        self.assertEqual(self.env['clickerp.mcp.connection']._endpoint(), 'http://localhost:8069/mcp')
        # alamat kosong disimpan tetap, supaya tidak ikut berubah saat Administrator masuk dari alamat lain
        icp = self.env['ir.config_parameter'].sudo()
        icp.set_str('web.base.url', 'http://127.0.0.1:8069')
        Settings.create({'clickerp_mcp_enabled': True, 'clickerp_mcp_public_url': False}).set_values()
        icp.set_str('web.base.url', 'http://10.0.0.5:8069')
        self.assertEqual(self.env['clickerp.mcp.connection']._endpoint(), 'http://127.0.0.1:8069/mcp')

    def test_cleanup(self):
        connection, _key = self.connect(allow_propose=True)
        log = self.env['clickerp.ai.log'].sudo()
        old = log.create([{'kind': 'tool_read', 'connection_id': connection.id}, {'kind': 'tool_read'}])
        self.env.flush_all()
        self.env.cr.execute("UPDATE clickerp_ai_log SET create_date = create_date - interval '400 days' WHERE id IN %s", (tuple(old.ids),))
        self.env.invalidate_all()
        self.env['clickerp.mcp.connection']._cron_cleanup()
        self.assertEqual(old.exists(), old[1])
