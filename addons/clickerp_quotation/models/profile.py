from odoo import api, fields, models
from odoo.exceptions import AccessError


class SalesProfile(models.Model):
    """Identitas salesperson yang tercetak di penawaran. Bagian kosong memakai data akun atau perusahaan."""
    _name = 'clickerp.sales.profile'
    _description = 'Profil Sales'
    _rec_name = 'user_id'
    _order = 'user_id'

    user_id = fields.Many2one('res.users', 'Salesperson', required=True, default=lambda s: s.env.user, ondelete='cascade', index=True,
                              domain=[('share', '=', False)])
    display_as = fields.Char('Nama di Penawaran', help='Kosong berarti memakai nama akun.')
    email = fields.Char('Email', help='Kosong berarti memakai email akun.')
    phone = fields.Char('Telepon / WhatsApp', help='Kosong berarti memakai telepon akun.')
    website = fields.Char('Website', help='Website yang ditampilkan untuk salesperson ini. Kosong berarti memakai website perusahaan.')

    email_template_ids = fields.One2many('clickerp.sales.template', 'profile_id', 'Templat Email', domain=[('channel', '=', 'email')])
    wa_template_ids = fields.One2many('clickerp.sales.template', 'profile_id', 'Templat WhatsApp', domain=[('channel', '=', 'whatsapp')])

    _user_unique = models.Constraint('unique(user_id)', 'Salesperson ini sudah punya profil. Buka profil yang sudah ada lalu ubah di sana.')

    def write(self, vals):
        # Hak akses memeriksa pemilik lama saja, jadi pemindahan profil ke orang lain dicegah di sini.
        if 'user_id' in vals and not self.env.su and not self.env.user.has_group('sales_team.group_sale_manager') and any(
                p.user_id.id != vals['user_id'] for p in self):
            raise AccessError(self.env._('Profil ini milik Anda dan tidak dapat dipindahkan ke orang lain. Minta Manajer Penjualan bila perlu.'))
        result = super().write(vals)
        if 'user_id' in vals:
            (self.email_template_ids | self.wa_template_ids)._sync_whatsapp()
        return result

    @api.model
    def _identity(self, user, company):
        user, company = user.sudo(), company.sudo()
        profile = self.sudo().search([('user_id', '=', user.id)], limit=1) if user else self.browse()
        return {'name': profile.display_as or user.name or '', 'email': profile.email or user.email or company.email or '',
                'phone': profile.phone or user.phone or company.phone or '', 'website': profile.website or company.website or ''}

    @api.model
    def action_open_mine(self):
        profile = self.search([('user_id', '=', self.env.uid)], limit=1) or self.create({'user_id': self.env.uid})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Profil Sales Saya'), 'res_model': self._name, 'res_id': profile.id,
                'view_mode': 'form', 'views': [(False, 'form')]}
