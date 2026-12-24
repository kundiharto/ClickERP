"""Jalur cepat Dossier: tempel tabel spesifikasi ("Atribut: nilai satuan" atau baris Excel) → baris spesifikasi produk.
Atribut dicari dari master yang ada; atribut yang belum ada TIDAK dibuat otomatis (master tata kelola) — baris itu dilewati dengan penjelasan.
Spesifikasi baru/ubah tidak terverifikasi; verifikasi tetap oleh Verifikator Teknis."""
import re

from odoo import models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_smartfill.models import parsers
from odoo.addons.clickerp_smartfill.models.parsers import hasil
from odoo.addons.clickerp_smartfill.models.service import smartfill_profile

MAX_ROWS = 200
VALUE_KEYS = {'value_number', 'value_min', 'value_max', 'value_text', 'value_enum', 'value_bool'}
_NUM = r'-?\d+(?:[.,]\d+)?'
_TRUE = {'ya', 'yes', 'ada', 'true', 'y', 'ok', 'tersedia'}
_FALSE = {'tidak', 'no', 'tidak ada', 'false', 'n', 'tanpa'}


def _split(line):
    for sep in ('\t', ':', ';'):
        if sep in line:
            left, right = line.split(sep, 1)
            return left.strip(' -•*·\t'), right.strip()
    return None, None


def _num(text):
    try:
        return parsers.to_number(text)
    except ValueError:
        return None


def _parse_value(attr, raw):
    """(parsed dict, unit_text, confidence, note) untuk satu atribut; parsed kosong = tak terbaca."""
    parsed, unit, confidence, note = _read_value(attr, raw)
    unsure = next((n for n in re.findall(_NUM, raw) if parsers.is_ambiguous_number(n)), None) if parsed and attr.value_type in ('number', 'range') else None
    if unsure:
        doubt = f'"{unsure}" dibaca sebagai {abs(_num(unsure)):.0f}. Bila maksudnya desimal, perbaiki angkanya'
        return parsed, unit, 'low', f'{note}; {doubt}' if note else doubt
    return parsed, unit, confidence, note


def _read_value(attr, raw):
    kind = attr.value_type
    text = raw.strip()
    if kind in ('number', 'range'):
        text = re.sub(r'(?<=\d)\s*[-–~]\s*(?=\d)', ' – ', text.replace('−', '-'))
        nums = re.findall(_NUM, text)
        unit = re.sub(_NUM, ' ', text).replace('–', ' ').replace('~', ' ').strip()
        unit = re.sub(r'\b(sampai|to|s/d|hingga|-)\b', ' ', unit).strip(' -–~')
        if kind == 'number' and len(nums) == 1 and _num(nums[0]) is not None:
            conf = 'high'
            if unit and attr.unit and unit.lower().replace(' ', '') != attr.unit.lower().replace(' ', ''):
                return {'value_number': _num(nums[0])}, unit, 'low', f'satuan "{unit}" berbeda dari satuan atribut "{attr.unit}" — periksa konversi'
            return {'value_number': _num(nums[0])}, unit, conf, ''
        if kind == 'range' and len(nums) == 2:
            lo, hi = _num(nums[0]), _num(nums[1])
            if lo is not None and hi is not None:
                if lo > hi:
                    return {'value_min': hi, 'value_max': lo}, unit, 'low', 'minimum dan maksimum tertukar; sudah dibalik — periksa'
                conf = 'high'
                if unit and attr.unit and unit.lower().replace(' ', '') != attr.unit.lower().replace(' ', ''):
                    return {'value_min': lo, 'value_max': hi}, unit, 'low', f'satuan "{unit}" berbeda dari "{attr.unit}"'
                return {'value_min': lo, 'value_max': hi}, unit, conf, ''
        return {}, unit, 'low', 'angka tidak terbaca atau jumlahnya tidak sesuai jenis nilai atribut'
    if kind == 'boolean':
        low = text.lower()
        if low in _TRUE:
            return {'value_bool': True}, '', 'high', ''
        if low in _FALSE:
            return {'value_bool': False}, '', 'high', ''
        return {}, '', 'low', 'harap tulis Ya atau Tidak'
    if kind == 'enum':
        for opt in attr._options():
            if opt.lower() == text.lower():
                return {'value_enum': opt}, '', 'high', ''
        return {}, '', 'low', 'pilihan tidak dikenal. Tersedia: %s' % ', '.join(attr._options())
    return ({'value_text': text[:200]}, '', 'medium', '') if text else ({}, '', 'low', 'kosong')


@smartfill_profile('pi.product.specs')
def _profile_specs(env, text, ctx):
    Attr = env['pi.spec.attribute']
    rows = []
    for line in (text or '').replace('\r', '').split('\n')[:MAX_ROWS * 2]:
        if not line.strip():
            continue
        left, right = _split(line)
        if not left or not right:
            continue
        attr = Attr.search([('name', '=ilike', left)], limit=1)
        conf = 'high'
        if not attr:
            near = Attr.search([('name', 'ilike', left)], limit=2)
            if len(near) == 1:
                attr, conf = near, 'medium'
        cells = {'name': hasil(left, 'rule', 'high')}
        if not attr:
            cells['value'] = hasil(right, 'rule', 'low', note='Atribut "%s" belum ada di master. Minta Admin Produk menambahkannya; baris ini dilewati.' % left)
            rows.append({'raw': line.strip(), 'cells': cells, 'skip': True})
            continue
        parsed, unit, vconf, note = _parse_value(attr, right)
        cells['attribute_id'] = hasil(attr.id, 'lookup', conf, display=attr.name)
        shown = right if not parsed else right.strip()
        cells['value'] = hasil(shown, 'rule', vconf if parsed else 'low', parsed=parsed, note=note)
        if attr.unit:
            cells['unit'] = hasil(attr.unit, 'lookup', 'high')
        rows.append({'raw': line.strip(), 'cells': cells, 'skip': not parsed})
    return {'fields': {}, 'rows': rows[:MAX_ROWS]}


class ProductTemplateSmartFill(models.Model):
    _inherit = 'product.template'

    def smartfill_apply(self, profile, payload):
        """Terapkan baris spesifikasi hasil tempel. Dijalankan dengan hak pengguna (tak ada sudo); AI tidak punya jalur ke sini."""
        self.ensure_one()
        if profile != 'pi.product.specs':
            raise UserError(self.env._('Profil isian "%s" tidak dikenal untuk produk.', profile))
        Spec = self.env['pi.product.spec']
        try:
            Spec.check_access('create')
        except AccessError:
            raise AccessError(self.env._('Menambah spesifikasi hanya untuk Purchasing, Verifikator Teknis, atau Admin Produk.'))
        created = changed = skipped = low = 0
        for row in (payload.get('rows') or [])[:MAX_ROWS]:
            cells = row.get('cells') or {}
            attr_cell, val_cell = cells.get('attribute_id'), cells.get('value')
            for cell in (attr_cell, val_cell):
                if cell is not None and (not isinstance(cell, dict) or cell.get('source') not in ('rule', 'lookup', 'ai')
                                         or cell.get('confidence') not in ('high', 'medium', 'low')):
                    raise UserError(self.env._('Data isian cepat tidak valid. Bacalah ulang teksnya lalu klik "Terapkan" lagi.'))
            attr = self.env['pi.spec.attribute'].browse(attr_cell.get('value')).exists() if attr_cell and isinstance(attr_cell.get('value'), int) else None
            parsed = {k: v for k, v in ((val_cell or {}).get('parsed') or {}).items() if k in VALUE_KEYS}
            if not attr or not parsed:
                skipped += 1
                continue
            existing = Spec.search([('product_tmpl_id', '=', self.id), ('attribute_id', '=', attr.id)], limit=1)
            vals = dict(parsed, source='datasheet')
            if existing:
                existing.write(vals)
                changed += 1
            else:
                Spec.create(dict(vals, product_tmpl_id=self.id, attribute_id=attr.id))
                created += 1
            if val_cell.get('confidence') == 'low':
                low += 1
        if payload.get('source_text'):
            self.sudo().message_post(author_id=self.env.user.partner_id.id, body=self.env._('Spesifikasi ditempel (Isian Cepat): %(c)s baru, %(u)s diubah, %(s)s dilewati.', c=created, u=changed, s=skipped))
        return {'applied': [], 'conflicts': [], 'created': created + changed, 'low': low, 'skipped': skipped}
