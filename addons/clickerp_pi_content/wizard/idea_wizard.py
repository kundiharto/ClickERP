"""Ide konten dari pengetahuan produk (aplikasi, FAQ, relasi, artikel). Berbasis aturan, tanpa AI."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.content import TYPES


class IdeaWizard(models.TransientModel):
    _name = 'pi.content.idea.wizard'
    _description = 'Ide Konten dari Pengetahuan Produk'

    product_ids = fields.Many2many('product.template', string='Produk')
    loaded = fields.Boolean(readonly=True)
    line_ids = fields.One2many('pi.content.idea.line', 'wizard_id', 'Ide')

    def _ideas(self, product):
        """[(judul, jenis, sumber, artikel)]"""
        _ = self.env._
        out = [(_('Cara kerja %s', product.name), 'educational', _('Spesifikasi produk'), False)]
        for app in product.pi_application_ids:
            out.append((_('%(p)s untuk %(a)s', p=product.name, a=app.name), 'seo', _('Aplikasi produk'), False))
        for faq in product.pi_faq_ids.filtered('reviewed'):
            out.append((faq.question, 'educational', _('FAQ yang sudah ditinjau'), False))
        for rel in product.pi_relation_ids:
            if rel.type == 'alternative':
                out.append((_('Perbandingan %(a)s dengan %(b)s', a=product.name, b=rel.to_tmpl_id.name), 'technical', _('Relasi alternatif'), False))
        if product.pi_relation_ids.filtered(lambda r: r.type in ('accessory', 'spare_part', 'consumable')):
            out.append((_('Aksesori dan suku cadang %s', product.name), 'product', _('Relasi produk'), False))
        out.append((_('Perawatan dan kalibrasi %s', product.name), 'technical', _('Topik umum'), False))
        for article in self.env['clickerp.knowledge.article'].search([('pi_product_ids', 'in', product.id)], limit=20):
            out.append((article.name, 'educational', _('Basis pengetahuan'), article.id))
        return out

    def action_load(self):
        self.ensure_one()
        if not self.product_ids:
            raise UserError(self.env._('Pilih produk dulu, lalu klik "Cari Ide".'))
        Content = self.env['pi.content']
        lines = []
        for product in self.product_ids:
            existing = {(t or '').strip().lower() for t in Content.search([('product_ids', 'in', product.id)]).mapped('title')}
            for title, kind, source, article in self._ideas(product):
                if title.strip().lower() not in existing:
                    lines.append((0, 0, {'title': title, 'type': kind, 'source': source, 'product_id': product.id, 'article_id': article}))
        self.write({'loaded': True, 'line_ids': [(5, 0, 0)] + lines})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Usulkan Ide Konten'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def action_create(self):
        self.ensure_one()
        chosen = self.line_ids.filtered('include')
        if not chosen:
            raise UserError(self.env._('Centang minimal satu ide pada kolom "Buat".'))
        contents = self.env['pi.content'].create([{
            'title': l.title, 'type': l.type, 'product_ids': [(6, 0, l.product_id.ids)], 'article_ids': [(6, 0, l.article_id.ids)]} for l in chosen])
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ide Dibuat'), 'res_model': 'pi.content', 'view_mode': 'list,form',
                'views': [(False, 'list'), (False, 'form')], 'domain': [('id', 'in', contents.ids)]}


class IdeaLine(models.TransientModel):
    _name = 'pi.content.idea.line'
    _description = 'Baris Ide Konten'

    wizard_id = fields.Many2one('pi.content.idea.wizard', required=True, ondelete='cascade')
    include = fields.Boolean('Buat')
    title = fields.Char('Judul')
    type = fields.Selection(TYPES, 'Jenis')
    source = fields.Char('Sumber Ide', readonly=True)
    product_id = fields.Many2one('product.template', 'Produk', readonly=True)
    article_id = fields.Many2one('clickerp.knowledge.article', 'Artikel', readonly=True)
