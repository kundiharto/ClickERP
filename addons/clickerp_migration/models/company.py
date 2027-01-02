"""Langkah Perusahaan: identitas di sistem lama dibandingkan dengan yang di sini, lalu dipilih."""
import re

from odoo import api, models
from odoo.exceptions import UserError

from ..lib import rules
from .partner import ref

FIELDS = ('name', 'street', 'street2', 'city', 'state_id', 'zip', 'country_id', 'phone', 'email', 'website', 'vat', 'logo')
PLAIN = {'vat': lambda text: re.sub(r'\D', '', text or ''), 'phone': rules.phone_key}      # titik dan spasi saja bukan perbedaan


class Migration(models.Model):
    _inherit = 'clickerp.migration'

    def _company_there(self, source):
        """Perusahaan milik akun yang dipakai menyambung, dengan wilayah sebagai nama dan kodenya."""
        user = source.rows('res.users', [('login', '=', self.login)], ['company_id'], limit=1)
        found = source.rows('res.company', [('id', '=', ref(user[0]['company_id']))] if user else [], list(FIELDS), limit=1)
        if not found:
            raise UserError(self.env._('Data perusahaannya tidak bisa dibaca dengan akun itu.'))
        row = found[0]
        country = source.rows('res.country', [('id', '=', ref(row.get('country_id')))], ['code'], limit=1)
        here = self.env['res.country'].sudo().search([('code', '=', country[0]['code'])], limit=1) if country else self.env['res.country']
        name = row['state_id'][1].split(' (')[0] if row.get('state_id') else ''
        state = self.env['res.country.state'].sudo().search([('country_id', '=', here.id), ('name', '=ilike', name)], limit=1) if name and here else self.env['res.country.state']
        return {**{key: row.get(key) or False for key in FIELDS}, 'country_id': here.id, 'state_id': state.id}

    @api.model
    def company_compare(self):
        mine = self._mine()
        mine._need('admin', 'link')
        there, company, rows = mine._ask(mine._company_there), mine.company_id, []
        for key in FIELDS:
            now, new = company[key], there[key]
            if key == 'logo':
                if new:
                    rows.append({'key': key, 'label': self.env._('Logo'), 'before': '' if company.uses_default_logo else self.env._('Sudah ada'), 'after': '', 'image': new if isinstance(new, str) else '', 'take': True})
                continue
            if isinstance(now, models.BaseModel):
                new = now.browse(new or 0)
                now, new = now.display_name or '', new.display_name or '' if new else ''
            plain = PLAIN.get(key, str)
            if new and (now or '') != new and not (now and plain(now) and plain(now) == plain(new)):
                rows.append({'key': key, 'label': company._fields[key].get_description(self.env, ['string'])['string'], 'before': now or '', 'after': new, 'image': '', 'take': True})
        return rows

    @api.model
    def company_apply(self, keys):
        """Yang dipilih saja yang diganti. Tanpa pilihan: identitas di sini dipertahankan."""
        mine = self._mine()
        mine._need('admin', 'link')
        if not isinstance(keys, list) or set(keys) - set(FIELDS):
            raise UserError(self.env._('Pilihannya tidak dikenali. Muat ulang halamannya.'))
        if keys:
            there = mine._ask(mine._company_there)
            values = {key: there[key] for key in FIELDS if key in keys and there[key]}
            if 'country_id' in values:      # provinsi dan NPWP diperiksa terhadap negaranya
                mine.company_id.country_id = values.pop('country_id')
            mine.company_id.write(values)
        mine.company_by = self.env.user
        return self.page()
