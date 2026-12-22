"""Relasi antarproduk: aksesori, kompatibel, suku cadang, konsumabel, alternatif, pelengkap."""
from odoo import api, fields, models
from odoo.exceptions import ValidationError

TYPES = [('accessory', 'Aksesori'), ('compatible', 'Kompatibel dengan'), ('spare_part', 'Suku Cadang'), ('consumable', 'Konsumabel'),
         ('alternative', 'Alternatif'), ('complementary', 'Pelengkap')]
# "A memiliki B": arah bermakna, sehingga tidak boleh berputar (A → B → … → A).
DIRECTED = ('accessory', 'spare_part', 'consumable')
# Hubungan sejajar: A↔B sama dengan B↔A, jadi pasangan terbalik dianggap duplikat.
SYMMETRIC = ('compatible', 'alternative', 'complementary')
INVERSE_LABELS = {'accessory': 'Aksesori dari', 'spare_part': 'Suku cadang dari', 'consumable': 'Konsumabel dari',
                  'compatible': 'Kompatibel dengan', 'alternative': 'Alternatif', 'complementary': 'Pelengkap'}


class ProductRelation(models.Model):
    _name = 'pi.product.relation'
    _description = 'Relasi Produk'
    _order = 'from_tmpl_id, type, id'

    from_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, ondelete='cascade', index=True)
    to_tmpl_id = fields.Many2one('product.template', 'Produk Terkait', required=True, ondelete='cascade', index=True)
    type = fields.Selection(TYPES, 'Jenis Relasi', required=True, default='accessory',
                            help='Aksesori/Suku cadang/Konsumabel: produk terkait milik produk ini (searah). Kompatibel/Alternatif/Pelengkap: sejajar (dua arah).')
    notes = fields.Char('Catatan', help='Mis. syarat kompatibilitas atau model yang cocok.')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(related='from_tmpl_id.company_id', store=True)

    _unique_relation = models.Constraint('unique(from_tmpl_id, to_tmpl_id, type)', 'Relasi dengan jenis yang sama untuk dua produk ini sudah ada.')

    @api.depends('from_tmpl_id', 'to_tmpl_id', 'type')
    def _compute_display_name(self):
        labels = dict(TYPES)
        for rec in self:
            rec.display_name = '%s → %s → %s' % (rec.from_tmpl_id.name or '', labels.get(rec.type, ''), rec.to_tmpl_id.name or '')

    @api.constrains('from_tmpl_id', 'to_tmpl_id', 'type')
    def _check_relation(self):
        Relation = self.sudo().with_context(active_test=False)
        labels = dict(TYPES)
        for rec in self:
            if rec.from_tmpl_id == rec.to_tmpl_id:
                raise ValidationError(self.env._('Produk "%(p)s" tidak dapat menjadi %(t)s bagi dirinya sendiri. Pilih produk lain.',
                                                 p=rec.from_tmpl_id.name, t=labels[rec.type].lower()))
            if rec.type in SYMMETRIC:
                reverse = Relation.search([('from_tmpl_id', '=', rec.to_tmpl_id.id), ('to_tmpl_id', '=', rec.from_tmpl_id.id), ('type', '=', rec.type)], limit=1)
                if reverse:
                    raise ValidationError(self.env._(
                        'Relasi "%(t)s" antara %(a)s dan %(b)s sudah tercatat dari arah sebaliknya. Hubungan ini dua arah; tidak perlu dicatat dua kali.',
                        t=labels[rec.type], a=rec.from_tmpl_id.name, b=rec.to_tmpl_id.name))
            else:
                chain = rec._find_path(rec.to_tmpl_id, rec.from_tmpl_id)
                if chain:
                    raise ValidationError(self.env._(
                        'Relasi ini membentuk lingkaran: %s. Aksesori, suku cadang, dan konsumabel harus bertingkat satu arah.',
                        ' → '.join(chain + [rec.to_tmpl_id.name])))

    def _find_path(self, start, goal):
        """Jalur dari `start` ke `goal` lewat relasi searah (selain relasi ini sendiri); daftar nama atau [] bila tidak ada."""
        Relation = self.sudo().with_context(active_test=False)
        stack, seen = [(start, [start.name])], {start.id}
        while stack:
            node, path = stack.pop()
            if node == goal:
                return path
            for edge in Relation.search([('from_tmpl_id', '=', node.id), ('type', 'in', DIRECTED), ('id', '!=', self.id)]):
                if edge.to_tmpl_id.id not in seen:
                    seen.add(edge.to_tmpl_id.id)
                    stack.append((edge.to_tmpl_id, path + [edge.to_tmpl_id.name]))
        return []

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        (records.from_tmpl_id | records.to_tmpl_id)._pi_dossier_refresh()
        return records

    def write(self, vals):
        products = self.from_tmpl_id | self.to_tmpl_id
        res = super().write(vals)
        (products | self.from_tmpl_id | self.to_tmpl_id)._pi_dossier_refresh()
        return res

    def unlink(self):
        products = self.from_tmpl_id | self.to_tmpl_id
        res = super().unlink()
        products._pi_dossier_refresh()
        return res
