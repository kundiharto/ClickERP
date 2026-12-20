import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError


def digits(value):
    return re.sub(r'\D', '', value or '')


class ResPartner(models.Model):
    _inherit = 'res.partner'

    clickerp_nik = fields.Char('NIK', help='Nomor Induk Kependudukan 16 digit (orang pribadi). Per PMK 112/2022 NIK berfungsi sebagai NPWP.')
    clickerp_npwp = fields.Char('NPWP (16 digit)', compute='_compute_clickerp_npwp', search='_search_clickerp_npwp',
                                help='Diturunkan dari kolom NPWP/NPWP (vat) bila 15 atau 16 digit; NPWP 15 digit diberi awalan 0. '
                                     'Untuk orang pribadi tanpa NPWP, dipakai NIK.')
    clickerp_has_npwp = fields.Boolean('Punya NPWP/NIK', compute='_compute_clickerp_npwp')
    clickerp_nitku = fields.Char('NITKU (22 digit)', compute='_compute_clickerp_npwp',
                                 help='NPWP 16 digit + 6 digit nomor tempat kegiatan usaha (kantor pusat 000000; diambil dari identitas tambahan ID_TKU bila ada).')

    @api.depends('vat', 'clickerp_nik', 'additional_identifiers')
    def _compute_clickerp_npwp(self):
        for p in self:
            d = digits(p.vat)
            npwp = ''
            if len(d) == 16:
                npwp = d
            elif len(d) == 15:
                npwp = '0' + d
            elif len(digits(p.clickerp_nik)) == 16:
                npwp = digits(p.clickerp_nik)
            p.clickerp_npwp = npwp
            p.clickerp_has_npwp = bool(npwp)
            tku = ''
            if npwp:
                tku = digits(p._get_additional_identifier('ID_TKU') if hasattr(p, '_get_additional_identifier') else '') or '000000'
            p.clickerp_nitku = npwp + tku.zfill(6)[-6:] if npwp else ''

    def _search_clickerp_npwp(self, operator, value):
        if operator in ('=', '!=') and value is False:
            return [('vat', '=' if operator == '=' else '!=', False)]
        return [('vat', operator, value)]

    @api.constrains('clickerp_nik')
    def _check_clickerp_nik(self):
        for p in self:
            if p.clickerp_nik and len(digits(p.clickerp_nik)) != 16:
                raise ValidationError(self.env._('NIK harus 16 digit (diisi: %s).', p.clickerp_nik))
