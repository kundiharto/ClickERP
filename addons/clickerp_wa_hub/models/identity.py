from odoo import api, fields, models
from odoo.exceptions import ValidationError

SYNC = [('unmatched', 'Belum Dipasangkan'), ('suggested', 'Usulan (email sama)'), ('verified', 'Terverifikasi'), ('missing', 'Hilang di OmniCRM')]


class WaUserMapping(models.Model):
    _name = 'clickerp.wa.user.mapping'
    _description = 'Pasangan Pengguna ClickERP dan OmniCRM'
    _inherit = ['mail.thread']
    _order = 'is_active desc, id'

    user_id = fields.Many2one('res.users', 'Pengguna ClickERP', domain=[('share', '=', False)], tracking=True, index=True, ondelete='restrict',
                              help='Pesan dari pengguna ini dikirim atas nama akun OmniCRM di sebelahnya, bukan akun admin bersama.')
    omni_user_id = fields.Char('ID Pengguna OmniCRM', required=True, tracking=True, copy=False)
    omni_name = fields.Char('Nama di OmniCRM')
    omni_email = fields.Char('Email di OmniCRM')
    sync_status = fields.Selection(SYNC, 'Hasil Sinkronisasi', default='unmatched', required=True, readonly=True, tracking=True, copy=False)
    last_verified_at = fields.Datetime('Terakhir Diperiksa', readonly=True, copy=False)
    is_active = fields.Boolean('Boleh Mengirim', tracking=True, copy=False,
                               help='Bila dimatikan, pengguna ini langsung tidak dapat mengirim WhatsApp dari ClickERP.')

    _user_unique = models.Constraint('unique(user_id)', 'Pengguna ClickERP ini sudah dipasangkan dengan akun OmniCRM lain.')
    _omni_unique = models.Constraint('unique(omni_user_id)', 'Akun OmniCRM ini sudah dipasangkan dengan pengguna ClickERP lain.')

    @api.depends('user_id', 'omni_name', 'omni_user_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.user_id.name or "?"} ↔ {rec.omni_name or rec.omni_user_id or "?"}'

    @api.constrains('user_id', 'is_active')
    def _check_user(self):
        for rec in self:
            if rec.is_active and not rec.user_id:
                raise ValidationError(self.env._('Pilih “Pengguna ClickERP” dulu sebelum mengaktifkan pasangan ini.'))
            if rec.user_id.share:
                raise ValidationError(self.env._('Pengguna portal tidak dapat dipasangkan. Pilih pengguna internal.'))

    def action_verify(self):
        for rec in self:
            if not rec.user_id:
                raise ValidationError(self.env._('Pilih “Pengguna ClickERP” dulu, lalu klik “Verifikasi & Aktifkan”.'))
            rec.write({'sync_status': 'verified', 'is_active': True, 'last_verified_at': fields.Datetime.now()})
        return True

    @api.model
    def _for_user(self, user):
        return self.sudo().search([('user_id', '=', user.id), ('is_active', '=', True), ('sync_status', '!=', 'missing')], limit=1)

    @api.model
    def _sync(self, remote):
        """Perbarui dari daftar akun OmniCRM. Email yang sama hanya menjadi usulan; mengaktifkannya tetap keputusan admin."""
        now, Mapping, seen = fields.Datetime.now(), self.sudo(), set()
        for item in remote:
            omni_id = str(item.get('id') or '')
            if not omni_id:
                continue
            seen.add(omni_id)
            email = (item.get('email') or '').strip().lower()
            vals = {'omni_name': item.get('name') or False, 'omni_email': email or False, 'last_verified_at': now}
            mapping = Mapping.search([('omni_user_id', '=', omni_id)], limit=1)
            if mapping:
                if mapping.sync_status == 'missing':
                    vals['sync_status'] = 'suggested' if mapping.user_id else 'unmatched'
                if item.get('is_active') is False:
                    vals['is_active'] = False
                mapping.write(vals)
                continue
            users = self.env['res.users'].sudo().search([('share', '=', False), '|', ('login', '=ilike', email), ('email', '=ilike', email)]) if email else []
            if len(users) == 1 and not Mapping.search_count([('user_id', '=', users.id)]):
                vals.update(user_id=users.id, sync_status='suggested')
            Mapping.create({'omni_user_id': omni_id, **vals})
        if seen:
            Mapping.search([('omni_user_id', 'not in', list(seen))]).write({'sync_status': 'missing', 'is_active': False})
