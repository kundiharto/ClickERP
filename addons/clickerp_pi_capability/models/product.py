from odoo import api, fields, models
from odoo.exceptions import UserError


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    pi_capability_ids = fields.One2many('pi.product.capability', 'product_tmpl_id', 'Kemampuan', copy=False)
    pi_capability_count = fields.Integer('Jumlah Kemampuan', compute='_compute_pi_capability_count')

    @api.depends('pi_capability_ids')
    def _compute_pi_capability_count(self):
        for rec in self:
            rec.pi_capability_count = len(rec.pi_capability_ids)

    def _pi_presets(self):
        """Preset kategori utama yang paling khusus, ditambah preset setiap kategori sekunder; satu baris per parameter."""
        self.ensure_one()
        Preset, found = self.env['pi.capability.preset'], self.env['pi.capability.preset']
        for category in (self.categ_id, *self.pi_secondary_categ_ids):
            while category:
                presets = Preset.search([('category_id', '=', category.id)])
                if presets:
                    found |= presets.filtered(lambda p: p.parameter_id not in found.parameter_id)
                    break
                category = category.parent_id
        return found

    def action_pi_prepare_capabilities(self):
        """Siapkan baris kosong sesuai kategori; pengguna tinggal mengisi angkanya."""
        self.ensure_one()
        presets = self._pi_presets()
        if not presets:
            raise UserError(self.env._('Kategori "%s" belum punya preset. Klik "Tambah baris" dan pilih parameternya, atau ganti kategori produk.', self.categ_id.display_name or '-'))
        missing = presets.filtered(lambda p: p.parameter_id not in self.pi_capability_ids.parameter_id)
        if not missing:
            raise UserError(self.env._('Semua parameter untuk kategori ini sudah ada. Tinggal isi angkanya.'))
        first = len(self.pi_capability_ids)
        self.env['pi.product.capability'].create([{
            'product_tmpl_id': self.id, 'parameter_id': p.parameter_id.id, 'unit_id': p.unit_id.id, 'method_id': p.parameter_id.default_method_id.id,
            'kind': p.kind, 'sequence': (first + position + 1) * 10} for position, p in enumerate(missing)])
        return True

    def action_pi_open_capabilities(self):
        self.ensure_one()
        return self._pi_list_action(self.env._('Kemampuan: %s', self.name), 'pi.product.capability')


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def _pi_effective_capabilities(self):
        """Kemampuan yang benar-benar berlaku untuk varian ini: baris seri yang tidak diganti, ditambah baris variannya."""
        self.ensure_one()
        rows = self.product_tmpl_id.pi_capability_ids
        own = rows.filtered(lambda r: r.product_id == self)
        shared = rows.filtered(lambda r: not r.product_id) - own.overrides_id
        return (shared | own.filtered(lambda r: not r.is_excluded)).sorted(lambda r: (r.sequence, r.id))
