import json
import shlex

from odoo import api, fields, models
from odoo.exceptions import UserError

APPS = [
    ('command', 'Aplikasi terminal (perintah siap tempel)'),
    ('desktop', 'Aplikasi desktop atau editor kode'),
    ('web', 'Aplikasi AI di web (masuk lewat peramban)'),
    ('other', 'Aplikasi lain'),
]


class McpConnectWizard(models.TransientModel):
    _name = 'clickerp.mcp.connect.wizard'
    _inherit = 'clickerp.mcp.scope'
    _description = 'Sambungkan Aplikasi AI'

    stage = fields.Selection([('choose', 'Pilih'), ('done', 'Salin')], default='choose', required=True)
    app = fields.Selection(APPS, 'Jenis Aplikasi', default='desktop', required=True)
    name = fields.Char('Nama', compute='_compute_name', store=True, readonly=False, required=True, precompute=True,
                       help='Untuk mengenali koneksi ini nanti, mis. “AI di laptop kantor”.')
    days = fields.Integer('Berlaku (hari)', default=90, required=True, help='Setelah itu aplikasi harus disambungkan ulang. Paling lama 365 hari.')
    connection_id = fields.Many2one('clickerp.mcp.connection', readonly=True)
    oauth_enabled = fields.Boolean(compute='_compute_info')
    can_cost = fields.Boolean(compute='_compute_info')
    endpoint = fields.Char('Alamat Sambungan', compute='_compute_info')
    # Hanya lewat di layar: tidak pernah disimpan ke database.
    secret = fields.Char('Kunci Sambungan', store=False, readonly=True)
    snippet = fields.Text('Pengaturan Siap Tempel', store=False, readonly=True)

    @api.depends('app')
    def _compute_name(self):
        labels = {'command': 'AI di terminal', 'desktop': 'AI di komputer saya', 'web': 'AI di web', 'other': 'Aplikasi AI'}
        for rec in self:
            if not rec.name or rec.name in labels.values():
                rec.name = labels.get(rec.app, 'Aplikasi AI')

    @api.depends('app')
    def _compute_info(self):
        from odoo.addons.clickerp_ai.models.ai_tools import can_see_cost
        Connection = self.env['clickerp.mcp.connection']
        enabled = self.env['clickerp.mcp.client']._setting('oauth_enabled')
        for rec in self:
            rec.endpoint, rec.oauth_enabled, rec.can_cost = Connection._endpoint(), enabled, can_see_cost(self.env)

    @api.model
    def _snippet(self, app, endpoint, secret):
        if app == 'command':
            return 'claude mcp add --transport http clickerp %s --header %s' % (shlex.quote(endpoint), shlex.quote('Authorization: Bearer %s' % secret))
        if app == 'desktop':
            return json.dumps({'mcpServers': {'clickerp': {'type': 'http', 'url': endpoint, 'headers': {'Authorization': 'Bearer %s' % secret}}}}, indent=2)
        return False

    def action_connect(self):
        self.ensure_one()
        if self.app == 'web':
            raise UserError('Aplikasi AI di web tidak memakai kunci. Salin “Alamat Sambungan”, tempel di aplikasi AI Anda, lalu setujui di layar ClickERP yang muncul.')
        connection = self.env['clickerp.mcp.connection']._open_connection(self.env.user, self.name, self._scope_vals(), days=self.days)
        secret = self.env['clickerp.mcp.token']._issue(connection, 'key')
        return {
            'type': 'ir.actions.act_window', 'name': 'Salin ke Aplikasi AI', 'res_model': self._name, 'view_mode': 'form', 'target': 'new',
            'context': {'default_stage': 'done', 'default_app': self.app, 'default_name': connection.name, 'default_connection_id': connection.id,
                        'default_secret': secret, 'default_snippet': self._snippet(self.app, connection._endpoint(), secret)}}

    def action_finish(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': 'Aplikasi Tersambung', 'res_model': 'clickerp.mcp.connection', 'view_mode': 'form',
                'res_id': self.connection_id.id}
