from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Domain
from odoo.tools import SQL

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({'clickerp.relation.type', 'clickerp.relation.label', 'clickerp.partner.relation', 'clickerp.partner.relation.side',
                            'clickerp.contact.role', 'clickerp.contact.recipient', 'clickerp.partner.social'})


class RelationType(models.Model):
    _name = 'clickerp.relation.type'
    _description = 'Jenis Hubungan'
    _order = 'sequence, id'

    name = fields.Char('Sebutan', required=True, help='Dibaca dari kontak yang sedang dibuka, misalnya “Kontraktor untuk” PT Contoh.')
    reverse_name = fields.Char('Sebutan di Sisi Lain', help='Yang terbaca dari kontak satunya, misalnya “Pengguna akhir dari”.')
    is_symmetric = fields.Boolean('Sama di Kedua Sisi', help='Misalnya “Satu grup usaha dengan”. Tidak bisa diubah setelah jenisnya dipakai.')
    sequence = fields.Integer('Urutan', default=10)
    active = fields.Boolean('Aktif', default=True)

    @api.depends('name', 'reverse_name', 'is_symmetric')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = rec.name if rec.is_symmetric or not rec.reverse_name else f'{rec.name} / {rec.reverse_name}'

    @api.constrains('name', 'is_symmetric', 'reverse_name')
    def _check_reverse(self):
        if any(not rec.is_symmetric and not (rec.reverse_name or '').strip() for rec in self):
            raise ValidationError(self.env._('Isi sebutan di sisi lain, atau nyalakan “Sama di Kedua Sisi”.'))

    def write(self, vals):
        if 'is_symmetric' in vals:
            changed = self.filtered(lambda rec: rec.is_symmetric != bool(vals['is_symmetric']))
            if changed and self.env['clickerp.partner.relation'].sudo().search_count([('type_id', 'in', changed.ids)], limit=1):
                raise UserError(self.env._('Jenis hubungan ini sudah dipakai, jadi arahnya tidak bisa diubah. Buat jenis baru, lalu arsipkan yang ini.'))
        res = super().write(vals)
        self.env['clickerp.relation.label'].invalidate_model()
        return res


class RelationLabel(models.Model):
    """Satu baris per sebutan, supaya pengguna cukup memilih kalimatnya tanpa memikirkan arah."""
    _name = 'clickerp.relation.label'
    _description = 'Sebutan Hubungan'
    _order = 'sequence, type_id, id'
    _auto = False

    name = fields.Char('Sebutan', readonly=True)
    type_id = fields.Many2one('clickerp.relation.type', 'Jenis Hubungan', readonly=True)
    reverse = fields.Boolean('Dari Sisi Lain', readonly=True)
    sequence = fields.Integer(readonly=True)
    active = fields.Boolean(readonly=True)

    @property
    def _table_sql(self) -> SQL:
        Type = self.env['clickerp.relation.type']
        return SQL("""(
            SELECT id * 2 AS id, name, id AS type_id, FALSE AS reverse, sequence, active FROM clickerp_relation_type
             UNION ALL
            SELECT id * 2 + 1, reverse_name, id, TRUE, sequence, active FROM clickerp_relation_type WHERE is_symmetric IS NOT TRUE)
        """, to_flush=[Type._fields[name] for name in ('name', 'reverse_name', 'is_symmetric', 'sequence', 'active')])


class PartnerRelation(models.Model):
    """Disimpan sekali per pasangan. Kedua sisinya dibaca dan diisi lewat `clickerp.partner.relation.side`."""
    _name = 'clickerp.partner.relation'
    _description = 'Hubungan Antarkontak'
    _order = 'id'

    partner_id = fields.Many2one('res.partner', 'Kontak', required=True, index=True, ondelete='cascade')
    type_id = fields.Many2one('clickerp.relation.type', 'Jenis Hubungan', required=True, index=True, ondelete='restrict')
    other_id = fields.Many2one('res.partner', 'Dengan', required=True, index=True, ondelete='cascade')
    date_from = fields.Date('Sejak')
    date_to = fields.Date('Sampai')
    note = fields.Char('Catatan')

    _not_self = models.Constraint('CHECK(partner_id != other_id)', 'Kontak tidak bisa berhubungan dengan dirinya sendiri. Pilih kontak lain.')
    _dates = models.Constraint('CHECK(date_from IS NULL OR date_to IS NULL OR date_from <= date_to)', 'Tanggal “Sampai” tidak boleh sebelum “Sejak”.')
    # Jaring terakhir bila dua orang menyimpan bersamaan; masa berlaku yang beririsan diperiksa di _check_twin
    _one_open = models.UniqueIndex('(partner_id, type_id, other_id) WHERE date_to IS NULL', 'Hubungan ini sudah tercatat.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.partner_id.name or ""} {(rec.type_id.name or "").lower()} {rec.other_id.name or ""}'.strip()

    # ------------------------------------------------------------------ satu bentuk baku per pasangan
    @api.model
    def _straight(self, left, relation, right):
        """Hubungan yang sama di kedua sisi selalu ditulis dari nomor kontak terkecil, jadi arah penulisannya tidak menghasilkan dua catatan."""
        return (right, left) if relation.is_symmetric and left and right and left > right else (left, right)

    def _straighten(self):
        for rec in self:
            left, right = self._straight(rec.partner_id.id, rec.type_id, rec.other_id.id)
            if left != rec.partner_id.id:
                super(PartnerRelation, rec).write({'partner_id': left, 'other_id': right})

    def _refresh_sides(self):
        """Tampilan kedua sisinya bukan tabel, jadi ingatannya dibersihkan di sini."""
        self.env['clickerp.partner.relation.side'].invalidate_model()
        self.env['res.partner'].invalidate_model(['relation_ids'])

    @api.model_create_multi
    def create(self, vals_list):
        Type, fixed = self.env['clickerp.relation.type'], []
        for vals in vals_list:
            left, right = self._straight(vals.get('partner_id'), Type.browse(vals.get('type_id')), vals.get('other_id'))
            self._refuse_twin(left, Type.browse(vals.get('type_id')), right, vals.get('date_from'), vals.get('date_to'))
            fixed.append({**vals, 'partner_id': left, 'other_id': right})
        records = super().create(fixed)
        records._refresh_sides()
        return records

    def write(self, vals):
        for rec in self:        # sebelum disimpan, supaya yang terbaca kalimat ini, bukan galat dari database
            left, relation, right = [vals.get(name, rec[name].id) for name in ('partner_id', 'type_id', 'other_id')]
            relation = rec.type_id.browse(relation)
            left, right = self._straight(left, relation, right)
            rec._refuse_twin(left, relation, right, vals.get('date_from', rec.date_from), vals.get('date_to', rec.date_to))
        res = super().write(vals)
        if {'partner_id', 'other_id', 'type_id'} & set(vals):
            self._straighten()
        self._refresh_sides()
        return res

    def unlink(self):
        res = super().unlink()
        self._refresh_sides()
        return res

    def _overlapping(self, left, relation, right, date_from, date_to):
        domain = Domain([('partner_id', '=', left), ('type_id', '=', relation.id), ('other_id', '=', right)])
        if date_to:
            domain &= Domain('date_from', '=', False) | Domain('date_from', '<=', date_to)
        if date_from:
            domain &= Domain('date_to', '=', False) | Domain('date_to', '>=', date_from)
        return self.sudo().search(domain)

    def _refuse_twin(self, left, relation, right, date_from, date_to):
        if left and left == right:
            raise ValidationError(self.env._('Kontak tidak bisa berhubungan dengan dirinya sendiri. Pilih kontak lain.'))
        if twin := (self._overlapping(left, relation, right, date_from, date_to) - self)[:1]:
            raise ValidationError(self.env._('Hubungan ini sudah tercatat untuk masa yang sama: %s. Ubah catatan yang ada, atau isi “Sampai” di yang lama.', twin.display_name))

    @api.constrains('partner_id', 'type_id', 'other_id', 'date_from', 'date_to')
    def _check_twin(self):
        """Untuk beberapa baris yang disimpan sekaligus."""
        for rec in self:
            left, right = self._straight(rec.partner_id.id, rec.type_id, rec.other_id.id)
            rec._refuse_twin(left, rec.type_id, right, rec.date_from, rec.date_to)

    # ------------------------------------------------------------------ penggabungan kontak
    @api.model
    def _move_partner(self, sources, target):
        """Dipanggil sebelum pemindah bawaan, yang menghapus semua baris kontak lama begitu satu saja bentrok."""
        Relation = self.sudo()
        for rec in Relation.search(['|', ('partner_id', 'in', sources.ids), ('other_id', 'in', sources.ids)]):
            if not rec.exists():        # sudah disatukan dengan baris sebelumnya
                continue
            left, right = [target.id if side in sources else side.id for side in (rec.partner_id, rec.other_id)]
            if left == right:       # keduanya sekarang kontak yang sama
                rec.unlink()
                continue
            left, right = self._straight(left, rec.type_id, right)
            period, rows = (rec.date_from, rec.date_to), rec
            while twins := Relation._overlapping(left, rec.type_id, right, *period) - rows:
                rows |= twins
                period = (min(rows.mapped('date_from')) if all(r.date_from for r in rows) else False, max(rows.mapped('date_to')) if all(r.date_to for r in rows) else False)
            notes = '; '.join(dict.fromkeys(n for n in rows.mapped('note') if n))
            (rows - rec).unlink()
            rec.write({'partner_id': left, 'other_id': right, 'date_from': period[0], 'date_to': period[1], 'note': notes or False})


class PartnerRelationSide(models.Model):
    """Hubungan dibaca dari satu kontak. Menulis di sini mengubah satu-satunya catatan di `clickerp.partner.relation`, dengan hak pengguna yang menulis."""
    _name = 'clickerp.partner.relation.side'
    _description = 'Hubungan dari Satu Kontak'
    _order = 'partner_id, id'
    _auto = False

    relation_id = fields.Many2one('clickerp.partner.relation', 'Catatan Hubungan', readonly=True)
    partner_id = fields.Many2one('res.partner', 'Kontak', required=True)
    label_id = fields.Many2one('clickerp.relation.label', 'Hubungan', required=True)
    other_id = fields.Many2one('res.partner', 'Dengan', required=True)
    date_from = fields.Date('Sejak', help='Boleh kosong bila tidak diketahui.')
    date_to = fields.Date('Sampai', help='Kosong berarti masih berlaku.')
    note = fields.Char('Catatan')
    is_current = fields.Boolean('Masih Berlaku', compute='_compute_is_current', search='_search_is_current')

    @property
    def _table_sql(self) -> SQL:
        Relation, Type = self.env['clickerp.partner.relation'], self.env['clickerp.relation.type']
        return SQL("""(
            SELECT r.id * 2 AS id, r.id AS relation_id, r.partner_id, r.type_id * 2 AS label_id, r.other_id, r.date_from, r.date_to, r.note FROM clickerp_partner_relation r
             UNION ALL
            SELECT r.id * 2 + 1, r.id, r.other_id, r.type_id * 2 + CASE WHEN t.is_symmetric THEN 0 ELSE 1 END, r.partner_id, r.date_from, r.date_to, r.note
              FROM clickerp_partner_relation r JOIN clickerp_relation_type t ON t.id = r.type_id)
        """, to_flush=[*(Relation._fields[name] for name in ('partner_id', 'type_id', 'other_id', 'date_from', 'date_to', 'note')), Type._fields['is_symmetric']])

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.label_id.name or ""} {rec.other_id.name or ""}'.strip()

    @api.depends('date_from', 'date_to')
    def _compute_is_current(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.is_current = (not rec.date_from or rec.date_from <= today) and (not rec.date_to or rec.date_to >= today)

    def _search_is_current(self, operator, value):
        if operator not in ('in', 'not in'):
            return NotImplemented
        today = fields.Date.context_today(self)
        found = Domain(['|', ('date_from', '=', False), ('date_from', '<=', today), '|', ('date_to', '=', False), ('date_to', '>=', today)])
        return found if (True in value) == (operator == 'in') else ~found

    @api.model
    def _to_relation(self, vals):
        label = self.env['clickerp.relation.label'].browse(vals.get('label_id'))
        if not label or not vals.get('other_id') or not vals.get('partner_id'):
            raise ValidationError(self.env._('Pilih hubungannya dan kontak yang berhubungan.'))
        left, right = (vals['other_id'], vals['partner_id']) if label.reverse else (vals['partner_id'], vals['other_id'])
        return {'type_id': label.type_id.id, 'partner_id': left, 'other_id': right, **{name: vals[name] for name in ('date_from', 'date_to', 'note') if name in vals}}

    @api.model_create_multi
    def create(self, vals_list):
        relations = self.env['clickerp.partner.relation'].create([self._to_relation(vals) for vals in vals_list])
        return self.browse(rel.id * 2 + (rel.partner_id.id != vals['partner_id']) for rel, vals in zip(relations, vals_list))

    def write(self, vals):
        for rec in self:
            moved = {name: vals.get(name, rec[name].id) for name in ('partner_id', 'label_id', 'other_id')}
            changed = {name: vals[name] for name in ('date_from', 'date_to', 'note') if name in vals}
            if any(moved[name] != rec[name].id for name in moved):
                changed = self._to_relation({**moved, **changed})
            rec.relation_id.write(changed)
        return True

    def unlink(self):
        self.relation_id.unlink()
        return True
