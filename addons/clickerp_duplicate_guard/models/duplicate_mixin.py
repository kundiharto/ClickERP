from collections import namedtuple

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import SQL

from odoo.addons.clickerp_smartfill.lib.identifiers import compact

LIMIT = 5
# certain: nomor resminya pasti sama, jadi tindakannya ditahan. Selain itu cukup peringatan.
Match = namedtuple('Match', 'record reason certain')


class DuplicateMixin(models.AbstractModel):
    """Data serupa yang sudah ada, dihitung saat mengetik dan ditampilkan di atas formulir dengan tautannya.

    Model pemakai mengisi `_duplicate_depends` dan `_duplicate_matches()`. Yang punya nomor resmi juga mengisi `_duplicate_hold_fields`
    dan `_duplicate_keys()`; penyimpanan dari layar dan dari impor lalu ditahan bila nomornya pasti sama. Proses otomatis tidak ditahan.

    Tulis mixin ini lebih dulu di `_inherit`, supaya `write` melihat isian lengkap sebelum model inti memecahnya (hr.employee ke hr.version).
    """
    _name = 'clickerp.duplicate.mixin'
    _description = 'Pencegah Data Ganda'

    _duplicate_depends = ()
    _duplicate_hold_fields = ()
    _duplicate_owner = 'user_id'

    clickerp_duplicates = fields.Json('Data Serupa', compute='_compute_clickerp_duplicates')

    # ------------------------------------------------------------------ diisi model pemakai
    def _duplicate_matches(self):
        """→ [Match, ...] untuk satu rekaman, dicari dengan sudo di perusahaan yang sama."""
        return []

    def _duplicate_detail(self):
        """Keterangan singkat data yang ditemukan, mis. tanggal dan statusnya."""
        return ''

    def _duplicate_keys(self):
        """Nomor resmi yang tidak boleh disimpan dua orang pada saat yang sama."""
        return []

    def _duplicate_hold_hint(self):
        return self.env._('Tidak bisa disimpan. Buka data yang sudah ada, atau perbaiki nomornya bila salah ketik.')

    # ------------------------------------------------------------------ tampilan
    @api.depends(lambda self: self._duplicate_depends)
    def _compute_clickerp_duplicates(self):
        for record in self:
            matches = record._duplicate_sorted()
            record.clickerp_duplicates = bool(matches) and {
                'model': self._name, 'hold': matches[0].certain, 'hint': record._duplicate_hold_hint() if matches[0].certain else '',
                'items': [record._duplicate_item(match) for match in matches]}

    def _duplicate_sorted(self):
        seen, result = set(), []
        for match in sorted(self._duplicate_matches(), key=lambda m: not m.certain):
            if match.record.id not in seen:
                seen.add(match.record.id)
                result.append(match)
        return result[:LIMIT]

    def _duplicate_item(self, match):
        """Data yang tidak boleh dibuka pengguna hanya disebut pemegangnya, tanpa judul dan tautan."""
        found = match.record.sudo()
        if self.env[self._name].browse(found.id)._filtered_access('read'):
            details = (match.reason, found._duplicate_detail())
            return {'id': found.id, 'name': found.display_name, 'info': ' · '.join(d for d in details if d)}
        owner = found[self._duplicate_owner].name if self._duplicate_owner else False
        return {'id': False, 'name': self.env._('Data yang tidak bisa Anda buka'),
                'info': ' · '.join(d for d in (match.reason, owner and self.env._('dipegang %s', owner)) if d)}

    # ------------------------------------------------------------------ pencarian nomor
    @api.model
    def _duplicate_same_number(self, name, value, domain):
        """Nomor yang sama tanpa membedakan huruf besar, spasi, dan tanda baca. Nomor terlalu pendek hanya dicocokkan persis."""
        Model = self.sudo().with_context(active_test=False)
        exact, loose = (value or '').strip().lower(), compact(value)
        if not exact:
            return Model.browse()
        query = Model._search(domain)
        column = query.table[name]
        same = SQL('lower(btrim(%s)) = %s', column, exact)
        if len(loose) >= 4 and any(c.isdigit() for c in loose):
            same = SQL("(%s OR regexp_replace(lower(%s), '[^a-z0-9]', '', 'g') = %s)", same, column, loose)
        query.add_where(same)
        return Model.browse(query)

    @api.model
    def _duplicate_same_text(self, left, right):
        return (left or '').strip().lower() == (right or '').strip().lower()

    # ------------------------------------------------------------------ penahan
    def _duplicate_hold(self):
        for record in self:
            for key in record._duplicate_keys():
                self.env['clickerp.duplicate.key'].sudo()._touch(f'{self._name}|{key}')
            certain = [m for m in record._duplicate_sorted() if m.certain]
            if certain:
                item = record._duplicate_item(certain[0])
                raise UserError(self.env._('Data ini sudah ada: %(name)s (%(info)s). %(hint)s', name=item['name'], info=item['info'],
                                           hint=record._duplicate_hold_hint()))

    def _duplicate_saving(self):
        ctx = self.env.context
        return bool(self._duplicate_hold_fields and (ctx.get('clickerp_duplicate_hold') or ctx.get('import_file'))) and not self.env.su

    def web_save(self, vals, specification, next_id=None):
        return super(DuplicateMixin, self.with_context(clickerp_duplicate_hold=True)).web_save(vals, specification, next_id=next_id)

    def web_save_multi(self, vals_list, specification):
        return super(DuplicateMixin, self.with_context(clickerp_duplicate_hold=True)).web_save_multi(vals_list, specification)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if self._duplicate_saving():
            records._duplicate_hold()
        return records

    def write(self, vals):
        checked = self._duplicate_saving() and set(self._duplicate_hold_fields) & set(vals)
        result = super().write(vals)
        if checked:
            self._duplicate_hold()
        return result
