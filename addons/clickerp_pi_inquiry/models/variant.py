"""Varian pada baris Inquiry: terisi sendiri bila teks permintaan menunjuk tepat satu varian, selain itu diminta memilih."""
from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .matching import norm


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    def _pi_variant_from_text(self, text):
        """Varian yang disebut di teks, atau kosong bila tidak ada atau lebih dari satu kemungkinan."""
        self.ensure_one()
        variants = self.product_variant_ids
        plain = f' {norm(text)} '
        exact = variants.filtered(lambda v: any(norm(k) and f' {norm(k)} ' in plain for k in (v.default_code, v.barcode)))
        if len(exact) == 1:
            return exact
        # atribut yang nilainya sama di semua varian tidak membedakan apa pun
        every = variants.product_template_attribute_value_ids
        shared = every.filtered(lambda v: all(v in p.product_template_attribute_value_ids for p in variants))
        named = variants.filtered(lambda p: (p.product_template_attribute_value_ids - shared) and all(
            norm(v.name) and f' {norm(v.name)} ' in plain for v in p.product_template_attribute_value_ids - shared))
        return named if len(named) == 1 else variants.browse()


class InquiryLine(models.Model):
    _inherit = 'pi.inquiry.line'

    product_id = fields.Many2one('product.product', 'Varian', domain="[('product_tmpl_id', '=', product_tmpl_id)]", index='btree_not_null',
                                 ondelete='restrict', copy=False, help='Terisi sendiri bila teks permintaan menyebut tepat satu varian.')
    needs_variant = fields.Boolean(compute='_compute_needs_variant')

    @api.depends('product_tmpl_id', 'product_id')
    def _compute_needs_variant(self):
        for rec in self:
            rec.needs_variant = len(rec.product_tmpl_id.product_variant_ids) > 1

    @api.constrains('product_id', 'product_tmpl_id')
    def _check_variant(self):
        for rec in self:
            if rec.product_id and rec.product_id.product_tmpl_id != rec.product_tmpl_id:
                raise ValidationError(self.env._('Varian %(v)s bukan bagian dari produk %(p)s. Pilih ulang variannya.',
                                                 v=rec.product_id.display_name, p=rec.product_tmpl_id.name or '-'))

    @api.onchange('product_tmpl_id', 'name')
    def _onchange_variant(self):
        for rec in self:
            if rec.product_id.product_tmpl_id != rec.product_tmpl_id:
                rec.product_id = False
            if rec.needs_variant and not rec.product_id:
                rec.product_id = rec.product_tmpl_id._origin._pi_variant_from_text(rec.name)

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [dict(vals) for vals in vals_list]
        for vals in vals_list:
            self._fill_variant(vals, vals.get('product_tmpl_id'), vals.get('name'))
        return super().create(vals_list)

    def write(self, vals):
        if 'product_tmpl_id' not in vals or 'product_id' in vals:
            return super().write(vals)
        for rec in self:   # varian lama tidak berlaku lagi untuk produk yang baru
            own = dict(vals)
            if rec.product_tmpl_id.id != vals['product_tmpl_id']:
                own['product_id'] = False
                self._fill_variant(own, vals['product_tmpl_id'], vals.get('name') or rec.name)
            super(InquiryLine, rec).write(own)
        return True

    @api.model
    def _fill_variant(self, vals, template_id, text):
        product = self.env['product.template'].browse(template_id) if template_id else None
        if product and not vals.get('product_id') and len(product.product_variant_ids) > 1:
            vals['product_id'] = product._pi_variant_from_text(text).id

    def _chosen_variant(self):
        """Varian yang akan ditawarkan; kosong bila masih harus dipilih."""
        self.ensure_one()
        variants = self.product_tmpl_id.product_variant_ids
        return self.product_id or (variants if len(variants) == 1 else variants.browse())
