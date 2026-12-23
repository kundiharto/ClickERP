import secrets
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError

from ..lib.guard import internal, is_internal, sha256_hex


class WaTrackableLink(models.Model):
    _name = 'clickerp.wa.trackable.link'
    _description = 'Tautan Aman WhatsApp'
    _order = 'id desc'

    token_hash = fields.Char('Sidik Token', required=True, readonly=True, index=True, help='Hanya sidik SHA-256 yang disimpan; tokennya sendiri tidak.')
    kind = fields.Selection([('portal', 'Halaman Dokumen'), ('file', 'Berkas untuk OmniCRM')], 'Jenis', required=True, readonly=True)
    dispatch_id = fields.Many2one('clickerp.wa.dispatch.log', 'Pesan', required=True, readonly=True, index=True, ondelete='cascade')
    attachment_id = fields.Many2one('ir.attachment', 'Berkas', readonly=True, ondelete='set null')
    expires_at = fields.Datetime('Berlaku Sampai', required=True, readonly=True)
    revoked = fields.Boolean('Dicabut', readonly=True)
    event_ids = fields.One2many('clickerp.wa.link.event', 'link_id', 'Kejadian', readonly=True)
    human_open_count = fields.Integer('Dibuka Orang', compute='_compute_opens')
    first_open_at = fields.Datetime('Pertama Dibuka', compute='_compute_opens')

    _token_unique = models.Constraint('unique(token_hash)', 'Tautan sudah ada.')

    @api.depends('event_ids.event_type')
    def _compute_opens(self):
        for rec in self:
            opens = rec.event_ids.filtered(lambda e: e.event_type == 'human_open')
            rec.human_open_count = len(opens)
            rec.first_open_at = min(opens.mapped('occurred_at')) if opens else False

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Tautan aman hanya dibuat oleh sistem saat pesan dikirim.'))
        return super().create(vals_list)

    @api.model
    def _issue(self, dispatch, kind, attachment=None, days=30):
        """→ (tautan, URL). Token mentah hanya ada di URL yang dikirim ke pelanggan."""
        token = secrets.token_urlsafe(32)
        link = internal(self.sudo()).create({'token_hash': sha256_hex(token), 'kind': kind, 'dispatch_id': dispatch.id,
                                             'attachment_id': attachment.id if attachment else False, 'expires_at': fields.Datetime.now() + timedelta(days=days)})
        return link, '%s/wa/%s/%s' % (self.env['clickerp.wa.config']._public_url(), 'l' if kind == 'portal' else 'f', token)

    @api.model
    def _find(self, token, kind):
        if not token or len(token) > 100:
            return self.sudo().browse()
        return self.sudo().search([('token_hash', '=', sha256_hex(token)), ('kind', '=', kind), ('revoked', '=', False),
                                   ('expires_at', '>', fields.Datetime.now())], limit=1)

    def _record(self):
        log = self.dispatch_id
        return self.env[log.res_model].sudo().browse(log.res_id).exists() if log.res_model in self.env else None

    def _note(self, event_type):
        internal(self.env['clickerp.wa.link.event'].sudo()).create({'link_id': self.id, 'event_type': event_type})


class WaLinkEvent(models.Model):
    _name = 'clickerp.wa.link.event'
    _description = 'Kejadian Tautan WhatsApp'
    _order = 'id desc'

    link_id = fields.Many2one('clickerp.wa.trackable.link', required=True, readonly=True, index=True, ondelete='cascade')
    event_type = fields.Selection([('human_open', 'Dibuka Orang'), ('preview_bot', 'Robot Pratinjau')], 'Kejadian', required=True, readonly=True)
    occurred_at = fields.Datetime('Waktu', required=True, readonly=True, default=fields.Datetime.now)

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Kejadian tautan hanya dicatat oleh sistem.'))
        return super().create(vals_list)
