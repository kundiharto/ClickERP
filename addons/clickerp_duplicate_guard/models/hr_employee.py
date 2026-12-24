from odoo import fields, models
from odoo.tools import email_normalize

from odoo.addons.clickerp_smartfill.lib.identifiers import compact

from .duplicate_mixin import Match

MIN_ID = 6     # "-" atau "belum ada" bukan nomor KTP


class HrEmployee(models.Model):
    _name = 'hr.employee'
    _inherit = ['clickerp.duplicate.mixin', 'hr.employee']

    _duplicate_depends = ('identification_id', 'work_email', 'company_id', 'active')
    _duplicate_hold_fields = ('identification_id',)
    _duplicate_owner = None

    clickerp_duplicates = fields.Json(groups='hr.group_hr_user')

    def _duplicate_id_number(self):
        number = compact(self.sudo().identification_id)
        return number if len(number) >= MIN_ID and any(c.isdigit() for c in number) else ''

    def _duplicate_matches(self):
        """NIK yang sama di perusahaan yang sama pasti orang yang sama. Yang sudah diarsipkan ditawarkan untuk diaktifkan lagi, tidak ditahan."""
        number, email = self._duplicate_id_number(), email_normalize(self.work_email or '')
        if not number and not email:
            return []
        matches = []
        for other in self.env['hr.employee'].sudo().with_context(active_test=False).search([
                ('id', '!=', self._origin.id), ('company_id', '=', self.company_id.id), '|', ('identification_id', '!=', False), ('work_email', '!=', False)]):
            if number and number == other._duplicate_id_number():
                matches.append(Match(other, self.env._('NIK sama') if other.active else self.env._('NIK sama, sudah diarsipkan: aktifkan lagi bila orangnya sama'),
                                     other.active and self.active))
            elif email and email == email_normalize(other.work_email or ''):
                matches.append(Match(other, self.env._('email kerja sama'), False))
        return matches

    def _duplicate_detail(self):
        return ' · '.join(filter(None, (self.job_id.name, self.department_id.name)))

    def _duplicate_keys(self):
        number = self._duplicate_id_number()
        return [f'{self.company_id.id}|{number}'] if number else []
