"""Ketentuan garansi: yang ditanggung dan tidak, dari yang paling khusus. Teks per produk tetap di Ketentuan Garansi versi penawarannya."""
from collections import namedtuple

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.sql import escape_like_value

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({'clickerp.warranty.policy', 'clickerp.warranty.term', 'clickerp.warranty.reason', 'clickerp.warranty.extension', 'clickerp.warranty.expense', 'clickerp.warranty.cost'})

Terms = namedtuple('Terms', 'covered excluded text')


def lines_of(text):
    return [line.strip(' \t-•*') for line in (text or '').splitlines() if line.strip(' \t-•*')]


class WarrantyTerm(models.Model):
    _name = 'clickerp.warranty.term'
    _description = 'Ketentuan Garansi Khusus'
    _order = 'categ_id, brand, id'

    policy_id = fields.Many2one('clickerp.warranty.policy', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='policy_id.company_id', store=True)
    categ_id = fields.Many2one('product.category', 'Kategori', ondelete='cascade', help='Termasuk kategori di bawahnya. Kosong berarti semua kategori.')
    brand = fields.Char('Merek', help='Tulis seperti di produknya. Kosong berarti semua merek.')
    covered_text = fields.Text('Yang Ditanggung', help='Kosong berarti mengikuti ketentuan umum.')
    excluded_text = fields.Text('Yang Tidak Ditanggung', help='Kosong berarti mengikuti ketentuan umum.')
    product_count = fields.Integer('Produk', compute='_compute_product_count', help='Jumlah produk yang cocok. 0 berarti kategorinya kosong atau mereknya salah ketik.')

    @api.depends('categ_id', 'brand')
    def _compute_product_count(self):
        for rec in self:
            domain = [('categ_id', 'child_of', rec.categ_id.id)] if rec.categ_id else []
            if (rec.brand or '').strip():
                domain.append(('pi_brand', '=ilike', escape_like_value(rec.brand.strip())))
            rec.product_count = self.env['product.template'].sudo().search_count(domain) if domain else 0

    @api.constrains('categ_id', 'brand', 'covered_text', 'excluded_text')
    def _check_scope(self):
        for rec in self:
            if not rec.categ_id and not (rec.brand or '').strip():
                raise ValidationError(self.env._('Pilih kategori atau tulis mereknya. Ketentuan untuk semua barang ditulis di atasnya.'))
            if not lines_of(rec.covered_text) and not lines_of(rec.excluded_text):
                raise ValidationError(self.env._('Tulis yang ditanggung atau yang tidak ditanggung.'))

    def _rank(self, product):
        """Makin besar makin khusus: merek dan kategori, lalu merek, lalu kategori terdalam. Kosong bila tidak berlaku untuk produk ini."""
        self.ensure_one()
        brand, path = (self.brand or '').strip().lower(), self.categ_id.parent_path or ''
        if brand and brand != (product.pi_brand or '').strip().lower() or path and not (product.categ_id.parent_path or '').startswith(path):
            return None
        return bool(brand), path.count('/')


class WarrantyPolicy(models.Model):
    _inherit = 'clickerp.warranty.policy'

    def _terms_for(self, product):
        """Ketentuan yang berlaku untuk satu produk. Bagian yang kosong pada ketentuan khusus mengikuti yang umum."""
        self.ensure_one()
        policy, product = self.sudo(), product.sudo()
        offer = self.env['pi.offer'].sudo().search([('product_tmpl_id', '=', product.product_tmpl_id.id), ('scope', '=', 'default'), ('company_id', '=', policy.company_id.id)], limit=1) if product else False
        own = offer and offer._effective_version(self.env.cr.now()).warranty_terms
        if lines_of(own):
            return Terms((), (), tuple(lines_of(own)))
        ranked = sorted(((term._rank(product), term.id, term) for term in policy.term_ids if term._rank(product)), reverse=True) if product else []
        covered, excluded = next((lines_of(t.covered_text) for _r, _i, t in ranked if lines_of(t.covered_text)), None), next((lines_of(t.excluded_text) for _r, _i, t in ranked if lines_of(t.excluded_text)), None)
        return Terms(tuple(covered or lines_of(policy.covered_text)), tuple(excluded or lines_of(policy.excluded_text)), ())

    def _terms_text(self, product):
        """Ketentuannya sebagai teks untuk dibaca di tiket dan kartu."""
        terms = self._terms_for(product)
        parts = [(self.env._('Ditanggung:'), terms.covered), (self.env._('Tidak ditanggung:'), terms.excluded)]
        return '\n'.join(terms.text) or '\n\n'.join('\n'.join([title, *(f'• {line}' for line in lines)]) for title, lines in parts if lines) or False


class WarrantyReason(models.Model):
    _name = 'clickerp.warranty.reason'
    _description = 'Alasan Penolakan Garansi'
    _order = 'sequence, id'

    name = fields.Char('Alasan', required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _name_unique = models.Constraint('unique(name)', 'Alasan ini sudah ada.')
