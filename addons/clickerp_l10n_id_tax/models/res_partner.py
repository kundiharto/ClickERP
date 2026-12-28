import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_smartfill.lib.identifiers import digits


# NPWP bisa berasal dari NIK, jadi nomornya hanya untuk akuntansi; statusnya (punya/tidak, salah panjang) boleh dibaca semua
NUMBER_GROUPS = 'account.group_account_invoice,account.group_account_readonly'


class ResPartner(models.Model):
    _inherit = 'res.partner'

    clickerp_nik = fields.Char('NIK', help='Nomor Induk Kependudukan 16 digit (orang pribadi). Per PMK 112/2022 NIK berfungsi sebagai NPWP.')
    clickerp_npwp = fields.Char('NPWP (16 digit)', compute='_compute_clickerp_npwp', compute_sudo=True, groups=NUMBER_GROUPS, search='_search_clickerp_npwp',
                                help='Diturunkan dari kolom NPWP/NPWP (vat) bila 15 atau 16 digit; NPWP 15 digit diberi awalan 0. '
                                     'Untuk orang pribadi tanpa NPWP, dipakai NIK.')
    clickerp_has_npwp = fields.Boolean('Punya NPWP/NIK', compute='_compute_clickerp_npwp', compute_sudo=True)
    clickerp_nitku = fields.Char('NITKU (22 digit)', compute='_compute_clickerp_npwp', compute_sudo=True, groups=NUMBER_GROUPS,
                                 help='NPWP 16 digit + 6 digit nomor tempat kegiatan usaha (kantor pusat 000000). '
                                      'Diambil dari TKU kontak ini, atau dari cabang dan perusahaan di atasnya.')

    clickerp_npwp_warning = fields.Char('Peringatan NPWP', compute='_compute_clickerp_npwp_warning', compute_sudo=True)

    @api.depends('vat', 'clickerp_nik', 'country_id')
    def _compute_clickerp_npwp_warning(self):
        """NPWP terisi tetapi bukan 15/16 digit: tidak boleh diam-diam diperlakukan sebagai "tanpa NPWP" (tarif PPh lebih tinggi)."""
        for p in self:
            n = len(digits(p.vat))
            indonesian = not p.country_id or p.country_id.code == 'ID'
            wrong = n and n not in (15, 16) and indonesian and not p.clickerp_has_npwp
            p.clickerp_npwp_warning = self.env._(
                'NPWP terisi %s digit, seharusnya 15 atau 16. Selama belum diperbaiki, mitra ini dianggap tanpa NPWP.', n) if wrong else False

    def _clickerp_tku(self):
        """Enam digit nomor cabang: milik kontak ini, atau cabang dan perusahaan di atasnya. Kantor pusat 000000."""
        partner = self
        while partner:
            if number := partner._get_additional_identifier('ID_TKU'):
                return number
            partner = partner.parent_id
        return '000000'

    @api.constrains('additional_identifiers')
    def _check_clickerp_tku(self):
        for p in self:
            number = p._get_additional_identifier('ID_TKU')
            if number and not re.fullmatch(r'[0-9]{6}', number):
                raise ValidationError(self.env._('TKU harus 6 digit, misalnya 000007 (diisi: %s).', number))

    @api.depends('vat', 'clickerp_nik', 'additional_identifiers', 'parent_id')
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
            p.clickerp_nitku = npwp + p._clickerp_tku() if npwp else ''

    def _search_clickerp_npwp(self, operator, value):
        if operator in ('=', '!=') and value is False:
            return [('vat', '=' if operator == '=' else '!=', False)]
        return [('vat', operator, value)]

    @api.constrains('clickerp_nik')
    def _check_clickerp_nik(self):
        for p in self:
            if p.clickerp_nik and len(digits(p.clickerp_nik)) != 16:
                raise ValidationError(self.env._('NIK harus 16 digit (diisi: %s).', p.clickerp_nik))
