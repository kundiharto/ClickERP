from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..lib.social import PLATFORMS, BadLink, clean


class PartnerSocial(models.Model):
    _name = 'clickerp.partner.social'
    _description = 'Media Sosial Kontak'
    _order = 'platform, id'
    _rec_name = 'url'

    partner_id = fields.Many2one('res.partner', 'Kontak', required=True, index=True, ondelete='cascade')
    url = fields.Char('Tautan atau @nama', required=True, help='Tempel tautannya, atau pilih medianya lalu tulis @nama.')
    platform = fields.Selection(PLATFORMS, 'Media', help='Terisi sendiri dari tautannya.')

    _url_unique = models.UniqueIndex('(partner_id, url)', 'Tautan ini sudah ada di kontak yang sama.')

    @api.model
    def _tidy(self, url, platform, company):
        try:
            return clean(url, platform, company)
        except BadLink as error:
            raise ValidationError({
                'scheme': self.env._('Hanya tautan web (http atau https) yang bisa disimpan: %s', url),
                'platform': self.env._('Pilih dulu medianya untuk “%s”, atau tempel tautan lengkapnya.', url),
            }.get(str(error)) or self.env._('Tautan “%s” tidak dikenali. Tempel tautan lengkapnya, atau tulis @nama tanpa spasi.', url)) from None

    @api.onchange('url', 'platform')
    def _onchange_url(self):
        """Yang belum bisa dibaca dibiarkan; ditolaknya baru saat disimpan."""
        try:
            self.platform, self.url = clean(self.url, self.platform, self.partner_id._is_organisation())
        except BadLink:
            pass

    @api.model_create_multi
    def create(self, vals_list):
        partners = self.env['res.partner'].browse([vals.get('partner_id') for vals in vals_list if vals.get('partner_id')])
        company = {partner.id: partner._is_organisation() for partner in partners}
        fixed = []
        for vals in vals_list:
            platform, url = self._tidy(vals.get('url'), vals.get('platform'), company.get(vals.get('partner_id')))
            fixed.append({**vals, 'platform': platform, 'url': url})
        return super().create(fixed)

    def write(self, vals):
        if not {'url', 'platform'} & set(vals):
            return super().write(vals)
        for rec in self:
            platform, url = self._tidy(vals.get('url', rec.url), vals.get('platform', rec.platform), rec.partner_id._is_organisation())
            super(PartnerSocial, rec).write({**vals, 'platform': platform, 'url': url})
        return True

    @api.model
    def _move_partner(self, sources, target):
        """Tautan yang sama tidak boleh dobel sesudah kontaknya digabung."""
        rows, known = self.sudo().search([('partner_id', 'in', sources.ids)]), set(self.sudo().search([('partner_id', '=', target.id)]).mapped('url'))
        for rec in rows:
            if rec.url in known:
                rec.unlink()
            else:
                known.add(rec.url)
                rec.partner_id = target
