"""Kategori produk bawaan diperluas menjadi taksonomi katalog. Satu kategori utama (categ_id), boleh banyak kategori sekunder."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_pi_core.models.product import PRODUCT_ADMIN

from ..lib.terms import normalized, split_terms

TERM_FIELDS = {'name', 'name_id', 'name_en', 'synonyms'}


class ProductCategory(models.Model):
    _name = 'product.category'
    _inherit = ['product.category', 'pi.master.mixin']
    _rec_name = 'complete_name'
    _rec_names_search = ['complete_name', 'name_en', 'code', 'search_key']

    name_id = fields.Char(related='name', store=False, readonly=False)

    @api.depends('name')
    def _compute_search_key(self):
        super()._compute_search_key()

    @api.model
    def _pi_same_terms(self, values, exclude=None):
        """Kategori yang sudah memakai salah satu istilah ini sebagai nama atau sinonim."""
        found = self.sudo().browse()
        for term in normalized(values):
            found |= self.sudo().search([('search_key', 'like', f'|{term}|'), ('id', 'not in', (exclude or self.browse()).ids)])
        return found

    def _pi_check_terms(self, values, exclude=None):
        """Satu istilah menunjuk satu kategori katalog (yang berkode). Kategori buatan sendiri boleh bernama sama, seperti bawaan Odoo."""
        same = self._pi_same_terms(values, exclude).filtered('code')
        if same:
            raise ValidationError(self.env._('Kategori ini sudah ada: %s. Pakai kategori itu, atau tambahkan nama ini sebagai sinonimnya.',
                                             ', '.join(same[:3].mapped('complete_name'))))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            if not self.env.user.has_group(PRODUCT_ADMIN):
                raise guide_error(self.env, self.env._('Kategori baru hanya dibuat oleh Admin Produk. Kirim lewat Produk Intelijen ▸ Produk ▸ Usulkan Kategori.'),
                                  'clickerp_pi_measure.action_category_proposal', self.env._('Usulkan Kategori'), operation='create', kind=AccessError)
            for vals in vals_list:
                self._pi_check_terms([vals.get('name') or vals.get('name_id'), vals.get('name_en'), *split_terms(vals.get('synonyms'))])
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and TERM_FIELDS & set(vals):
            values = [vals.get('name') or vals.get('name_id'), vals.get('name_en'), *split_terms(vals.get('synonyms'))]
            for rec in self:
                self._pi_check_terms(values, exclude=rec)
        return super().write(vals)


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    pi_secondary_categ_ids = fields.Many2many('product.category', 'pi_product_secondary_categ_rel', 'product_tmpl_id', 'categ_id', 'Kategori Sekunder',
                                              help='Kategori lain yang juga cocok, supaya produk ditemukan dari beberapa arah. Akun dan penilaian stok '
                                                   'tetap mengikuti kategori utama.')
    pi_industry_ids = fields.Many2many('res.partner.industry', 'pi_product_industry_rel', 'product_tmpl_id', 'industry_id', 'Industri',
                                       help='Industri yang biasa memakai produk ini. Daftarnya sama dengan industri pada kontak.')

    def _pi_all_categories(self):
        """Kategori utama beserta induknya, lalu kategori sekunder beserta induknya; yang paling khusus lebih dulu."""
        self.ensure_one()
        found = self.env['product.category']
        for categ in (self.categ_id | self.pi_secondary_categ_ids):
            while categ:
                found |= categ
                categ = categ.parent_id
        return found
