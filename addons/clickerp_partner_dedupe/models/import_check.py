"""Tes impor kontak: sebutkan baris yang telepon, email, NPWP, atau NIK-nya tidak sah, tanpa menahan impornya.

Hasilnya dikirim di `clickerp_row_warnings`, bukan di `messages`: layar impor Odoo menganggap setiap isi `messages`, juga yang bertipe
warning, sebagai kegagalan, berhenti di kelompok baris pertama, dan menulis "Import failed"."""
import re

from odoo import models

from ..services import normalizer as nz

CHECKED = {'phone': 'Telepon', 'email': 'Email', 'vat': 'NPWP', 'clickerp_nik': 'NIK'}
EXTENSION = re.compile(r'(?:ext|ekst|x|#)\.?\s*\d+\s*$', re.IGNORECASE)
COLUMN = re.compile(r'(?:(.*?)/)??(country_id(?:/\.?id)?|[^/]+)')     # "child_ids/phone" → ("child_ids", "phone")


def valid_phone(raw, region='ID'):
    """Huruf ditolak lebih dulu: pustaka teleponnya mengubah huruf menjadi angka tombol, jadi "0812-BUDI-1234" akan dianggap sah."""
    number = EXTENSION.sub('', raw)
    return not re.search(r'[^\W\d_]', number) and bool(nz.normalize_phone_e164(number, region))


def valid_email(raw):
    """Satu isian boleh memuat beberapa alamat, seperti di kontak; semuanya harus sah."""
    parts = [part for part in re.split(r'[,;\n]', raw) if part.strip()]
    return bool(nz.normalize_email(raw).email) or bool(parts) and all(nz.normalize_email(part).email for part in parts)


class BaseImport(models.TransientModel):
    _inherit = 'base_import.import'

    def _parse_import_data(self, data, import_fields, options):
        if 'clickerp_check' in options:
            options['clickerp_check'] = data, import_fields
        return super()._parse_import_data(data, import_fields, options)

    def execute_import(self, fields, columns, options, dryrun=False):
        if not dryrun or self.res_model != 'res.partner':
            return super().execute_import(fields, columns, options, dryrun=dryrun)
        skip, limit = options.get('skip') or 0, options.get('limit')
        options['clickerp_check'] = None
        result = super().execute_import(fields, columns, options, dryrun=dryrun)
        rows, import_fields = options.pop('clickerp_check') or ([], [])
        if result.get('nextrow'):
            rows = rows[:result['nextrow'] - skip]
        elif not result.get('ids'):
            rows = rows[:limit]
        # nomor baris seperti di berkasnya: mulai dari 1, judul kolom ikut dihitung
        result['clickerp_row_warnings'] = self._contact_row_warnings(rows, import_fields, skip + (2 if options.get('has_headers') else 1))
        return result

    def _contact_row_warnings(self, rows, import_fields, first):
        """[{'label': 'Telepon', 'rows': [[nomor baris, isi, nama kontak], …]}]; isian kosong dilewati."""
        places = {}
        for index, path in enumerate(import_fields):
            prefix, name = COLUMN.fullmatch(path).groups(default='')
            if not prefix or self._is_contact_path(prefix):
                places.setdefault(prefix, {})[name] = index
        default_region = (self.env['ir.config_parameter'].sudo().get_str('clickerp_dedupe.place_default_country') or 'ID').upper()
        countries, found = {}, {}
        for number, row in enumerate(rows, first):
            for columns in places.values():
                def cell(name):
                    return str(row[columns[name]] or '').strip() if name in columns else ''

                code = next((self._country_code(name, cell(name), countries) for name in ('country_id', 'country_id/id', 'country_id/.id') if cell(name)), '')
                checks = {'phone': lambda v: valid_phone(v, code or default_region), 'email': valid_email,
                          'vat': lambda v: v == '/' or code not in ('', 'ID') or bool(nz.normalize_tax_id(v)), 'clickerp_nik': lambda v: bool(nz.normalize_nik(v))}
                for name, check in checks.items():
                    value = cell(name)
                    if value and not check(value):
                        found.setdefault(name, []).append([number, value[:60], cell('name')[:60]])
        return [{'label': label, 'rows': found[name]} for name, label in CHECKED.items() if name in found]

    def _is_contact_path(self, path):
        """Kolom anak, mis. "child_ids/phone", juga milik kontak."""
        model = self.env['res.partner']
        for name in path.split('/'):
            field = model._fields.get(name)
            if not field or not field.relational:
                return False
            model = self.env[field.comodel_name]
        return model._name == 'res.partner'

    def _country_code(self, name, value, cache):
        if (name, value) not in cache:
            Country = self.env['res.country']
            if name == 'country_id/.id':
                country = Country.browse(int(value) if value.isdigit() else []).exists()
            elif name == 'country_id/id':
                country = self.env.ref(value, raise_if_not_found=False) or Country
            else:
                country = Country.browse([i for i, _label in Country.name_search(value, operator='=', limit=1)])
            cache[name, value] = country.code if country._name == 'res.country' and country else ''
        return cache[name, value]
