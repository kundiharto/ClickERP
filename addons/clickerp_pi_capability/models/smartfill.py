"""Jalur cepat: tempel tabel dari datasheet. Server membaca ulang setiap baris saat diterapkan, jadi angka dari peramban tidak pernah dipercaya
dan asal datanya (dibaca aturan) memang benar. Hasilnya draft; verifikasi tetap oleh manusia."""
from odoo import models
from odoo.exceptions import AccessError

from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.addons.clickerp_smartfill.models.parsers import hasil
from odoo.addons.clickerp_smartfill.models.service import smartfill_profile

from ..lib.datasheet import parse_line

PROFILE = 'pi.product.capabilities'
MAX_ROWS = 200


def read_line(env, line):
    """(label, nilai siap simpan atau None, tampilan, alasan bila dilewati, perlu dicek)."""
    parsed = parse_line(line)
    if not parsed:
        label, colon, rest = line.partition(':')
        if not colon or not label.strip() or not rest.strip():
            return None   # judul atau baris kosong
        return label.strip(), None, line, env._('Tidak ada rentang angka yang bisa dibaca, jadi baris ini dilewati.'), True
    label = parsed['label']
    parameter = env['pi.measurement.parameter']._match_term(label)
    if len(parameter) != 1:
        return label, None, line, env._('Parameter "%s" belum ada di master, jadi baris ini dilewati.', label), True
    Unit = env['pi.measurement.unit']
    unit = Unit._find_symbol(parsed['unit'], parameter.scale_ids)
    if not unit:
        return parameter.name_id, None, line, env._('Satuan "%(u)s" tidak dikenal untuk %(p)s.', u=parsed['unit'] or '-', p=parameter.name_id), True
    vals = {'parameter_id': parameter.id, 'unit_id': unit.id, 'method_id': parameter.default_method_id.id, 'range_min': parsed['low'] or 0,
            'range_max': parsed['high'] or 0, 'min_unbounded': parsed['open_low'], 'max_unbounded': parsed['open_high']}
    notes = [env._('Angka bisa dibaca sebagai ribuan atau desimal. Cocokkan dengan datasheet.')] if parsed['doubtful'] else []
    vals.update({k: parsed[k] for k in ('accuracy_rel_pct', 'accuracy_rel_basis', 'accuracy_digits', 'accuracy_class', 'accuracy_note') if parsed.get(k)})
    if parsed.get('accuracy_abs'):
        accuracy_unit = Unit._find_symbol(parsed['accuracy_unit'], unit.scale_id) if parsed['accuracy_unit'] else unit
        if accuracy_unit:
            vals.update(accuracy_abs=parsed['accuracy_abs'], accuracy_unit_id=accuracy_unit.id if accuracy_unit != unit else False)
        else:
            vals['accuracy_note'] = f"±{parsed['accuracy_abs']:g} {parsed['accuracy_unit']}"
            notes.append(env._('Satuan akurasi tidak dikenal, jadi disimpan sebagai teks.'))
    if parsed.get('resolution'):
        written = parsed.get('resolution_unit')
        resolution_unit = Unit._find_symbol(written, unit.scale_id) if written else unit
        if resolution_unit == unit or (resolution_unit and 'named_formula' not in (resolution_unit.strategy, unit.strategy)):
            vals['resolution'] = resolution_unit._convert(parsed['resolution'], unit, delta=True)['value']
        else:
            notes.append(env._('Satuan resolusi tidak dikenal, jadi resolusinya tidak diisi.'))
    preview = env['pi.product.capability'].new(vals)
    resolution = env._('resolusi %(v)s %(u)s', v=unit._format(vals['resolution']), u=unit.symbol) if vals.get('resolution') else ''
    shown = ' · '.join(filter(None, [preview.range_text, preview.accuracy_text, resolution]))
    return parameter.name_id, vals, shown, ' '.join(notes), bool(notes)


@smartfill_profile(PROFILE)
def _profile_capabilities(env, text, ctx):
    rows = []
    for line in (text or '').replace('\r', '').split('\n')[:MAX_ROWS * 2]:
        found = read_line(env, line) if line.strip() else None
        if found:
            label, vals, shown, note, doubtful = found
            rows.append({'raw': line.strip(), 'skip': not vals, 'cells': {
                'name': hasil(label, 'rule', 'high'), 'value': hasil(shown, 'rule', 'low' if doubtful else 'high', note=note)}})
    return {'fields': {}, 'rows': rows[:MAX_ROWS]}


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    def smartfill_apply(self, profile, payload):
        if profile != PROFILE:
            return super().smartfill_apply(profile, payload)
        self.ensure_one()
        Capability = self.env['pi.product.capability']
        try:
            Capability.check_access('create')
        except AccessError:
            raise AccessError(self.env._('Menambah kemampuan hanya untuk Purchasing, Verifikator Teknis, atau Admin Produk.')) from None
        self.check_access('read')
        fresh, touched, skipped, low = [], Capability, 0, 0
        for row in (payload.get('rows') or [])[:MAX_ROWS]:
            found = read_line(self.env, str(row.get('raw') or '')[:500])
            vals = found and found[1]
            if not vals or any(self._pi_same_range(vals, other) for other in fresh) or any(
                    self._pi_same_range(vals, c._pi_range_vals()) for c in self.pi_capability_ids):
                skipped += 1
                continue
            low += found[4]
            # baris yang sudah disiapkan tetapi masih kosong diisi; yang sudah berisi tidak pernah ditimpa
            empty = (self.pi_capability_ids - touched).filtered(lambda c, v=vals: c.parameter_id.id == v['parameter_id'] and not c.product_id
                                                                 and not c.range_filled and c.tech_status == 'draft')[:1]
            if empty:
                internal(empty).with_context(pi_skip_revision=True).write(dict(vals, data_source='rule_regex', maker_ids=[(5,)]))
                touched |= empty
            else:
                fresh.append(vals)
        last = max(self.pi_capability_ids.mapped('sequence'), default=0)
        touched |= internal(Capability).with_context(pi_skip_revision=True).create([
            dict(vals, product_tmpl_id=self.id, data_source='rule_regex', sequence=last + 10 * (n + 1)) for n, vals in enumerate(fresh)])
        if touched:
            names = ', '.join(touched[:5].mapped('display_name'))
            self._pi_spec_changed(self.env._('Kemampuan ditempel dari datasheet: %s', names))
        return {'applied': [], 'conflicts': [], 'created': len(touched), 'low': low, 'skipped': skipped}

    @staticmethod
    def _pi_same_range(a, b):
        keys = ('parameter_id', 'unit_id', 'range_min', 'range_max', 'min_unbounded', 'max_unbounded')
        return all((a.get(k) or 0) == (b.get(k) or 0) for k in keys)


class Capability(models.Model):
    _inherit = 'pi.product.capability'

    def _pi_range_vals(self):
        self.ensure_one()
        return {} if self.product_id else {'parameter_id': self.parameter_id.id, 'unit_id': self.unit_id.id, 'range_min': self.range_min, 'range_max': self.range_max,
                                           'min_unbounded': self.min_unbounded, 'max_unbounded': self.max_unbounded}
