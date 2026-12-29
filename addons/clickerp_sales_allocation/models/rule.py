import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class AllocationRule(models.Model):
    """Keahlian, wilayah, atau kanal yang dipegang orang tertentu."""
    _name = 'clickerp.allocation.rule'
    _description = 'Aturan Khusus Pembagian'
    _inherit = ['mail.thread']
    _order = 'sequence, id'

    name = fields.Char('Nama Aturan', required=True, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    keywords = fields.Char('Kata pada Kebutuhannya', tracking=True, help='Pisahkan dengan koma. Cukup salah satu yang disebut. Contoh: gas detector, H2S.')
    channel_ids = fields.Many2many('pi.inquiry.channel', string='Kanal')
    places = fields.Char('Kota atau Provinsi', tracking=True, help='Pisahkan dengan koma. Dibaca dari lokasi kebutuhan, lalu alamat pelanggannya.')
    kind = fields.Selection([('must', 'Hanya mereka'), ('prefer', 'Mereka didahulukan')], 'Akibatnya', default='prefer', required=True, tracking=True)
    user_ids = fields.Many2many('res.users', string='Sales', required=True, domain="[('share', '=', False)]")

    @api.constrains('keywords', 'channel_ids', 'places', 'user_ids')
    def _check_condition(self):
        for rec in self:
            if not (rec._parts(rec.keywords) or rec.channel_ids or rec._parts(rec.places)):
                raise ValidationError(self.env._('Isi paling sedikit satu syarat: kata, kanal, atau kota.'))
            if not rec.user_ids:
                raise ValidationError(self.env._('Pilih salesnya.'))

    @staticmethod
    def _parts(text):
        return [part.strip().casefold() for part in (text or '').split(',') if part.strip()]

    def _fits(self, ask):
        """Semua syarat yang diisi harus terpenuhi. `ask`: {'text', 'channel', 'place'}."""
        self.ensure_one()

        def said(words, text):
            return any(re.search(rf'(?<!\w){re.escape(word)}(?!\w)', text) for word in words)
        words, places = self._parts(self.keywords), self._parts(self.places)
        return (not words or said(words, ask['text'])) and (not self.channel_ids or ask['channel'] in self.channel_ids.ids) and (not places or said(places, ask['place']))
