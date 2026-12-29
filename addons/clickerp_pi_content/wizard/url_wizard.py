"""Jalur cepat: tempel daftar URL → halaman produk per website. Website dikenali dari domain, produk dari kode/nama.
Tidak membuat permintaan jaringan dan tidak menimpa URL yang sudah tercatat."""
import re

from odoo import api, fields, models
from odoo.exceptions import UserError

CONF = [('high', 'Tinggi'), ('medium', 'Sedang'), ('low', 'Rendah — periksa')]
URL = re.compile(r'https?://\S+', re.IGNORECASE)


class UrlWizard(models.TransientModel):
    _name = 'pi.content.url.wizard'
    _description = 'Tempel Daftar URL'

    text = fields.Text('Daftar URL', help='Satu URL per baris. Boleh diawali kode produk, mis. "TST-425 https://www.contoh.co.id/produk/425".')
    product_id = fields.Many2one('product.template', 'Produk (untuk semua baris)', help='Dipakai bila baris tidak menyebut kode produk.')
    analyzed = fields.Boolean(readonly=True)
    line_ids = fields.One2many('pi.content.url.line', 'wizard_id', 'Hasil Pembacaan')

    def _reopen(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tempel Daftar URL'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def _find_product(self, words):
        Product = self.env['product.template']
        text = words.strip(' \t-|;,:')
        if not text:
            return self.product_id, 'high'
        found = Product.search([('default_code', '=ilike', text.replace('%', '\\%').replace('_', '\\_'))], limit=2)
        if len(found) == 1:
            return found, 'high'
        found = Product.search([('name', '=ilike', text.replace('%', '\\%').replace('_', '\\_'))], limit=2)
        if len(found) == 1:
            return found, 'medium'
        found = Product.search([('name', 'ilike', text)], limit=2)
        if len(found) == 1:
            return found, 'low'
        return Product, 'low'

    def action_analyze(self):
        self.ensure_one()
        if not (self.text or '').strip():
            raise UserError(self.env._('Tempel minimal satu URL, lalu klik "Baca".'))
        Website = self.env['pi.website']
        Mapping = self.env['pi.product.website']
        lines, seen = [], set()
        for raw in self.text.splitlines():
            if not raw.strip():
                continue
            match = URL.search(raw)
            url = match.group(0).rstrip('.,;)>]') if match else ''
            website = Website._match_url(url) if url else Website
            product, confidence = self._find_product(raw.replace(match.group(0), ' ') if match else raw)
            note = False
            if not url:
                note = self.env._('Tidak ada URL di baris ini.')
            elif not website:
                note = self.env._('Domain belum terdaftar di Website.')
            elif website._url_problem(url):
                note = website._url_problem(url)
            elif not product:
                note = self.env._('Produk belum dikenali. Pilih produknya.')
            elif website._url_clash(url, product=product):
                note = self.env._('Alamatnya dipakai halaman "%s".', website._url_clash(url, product=product))
            elif (product.id, website.id) in seen:
                note = self.env._('Produk dan website ini sudah ada di baris sebelumnya.')
            elif self.env['pi.product.website']._excluded(product, website):
                note = self.env._('Rencananya "Jangan ditampilkan di sini".')
            elif Mapping.search([('product_tmpl_id', '=', product.id), ('website_id', '=', website.id), ('url', '!=', False)]):
                note = self.env._('Sudah punya URL; tidak ditimpa.')
            if product and website:
                seen.add((product.id, website.id))
            lines.append((0, 0, {'raw': raw.strip(), 'url': url, 'website_id': website.id, 'product_id': product.id,
                                 'confidence': confidence, 'note': note,
                                 'include': bool(url and website and product and not note and confidence != 'low')}))
        self.write({'analyzed': True, 'line_ids': [(5, 0, 0)] + lines})
        return self._reopen()

    def action_apply(self):
        self.ensure_one()
        Mapping = self.env['pi.product.website']
        created = self.env['pi.product.website']
        for line in self.line_ids.filtered('include'):
            if not (line.url and line.website_id and line.product_id):
                raise UserError(self.env._('Baris "%s" belum lengkap. Lengkapi produk/website atau hilangkan centang "Simpan".', line.raw))
            existing = Mapping.search([('product_tmpl_id', '=', line.product_id.id), ('website_id', '=', line.website_id.id)], limit=1)
            if not existing:
                created |= Mapping.create({'product_tmpl_id': line.product_id.id, 'website_id': line.website_id.id, 'url': line.url})
            elif not existing.url:
                existing.url = line.url
                created |= existing
        if not created:
            raise UserError(self.env._('Tidak ada baris baru untuk disimpan.'))
        return {'type': 'ir.actions.act_window', 'name': self.env._('Halaman Produk Tercatat'), 'res_model': 'pi.product.website',
                'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': [('id', 'in', created.ids)]}


class UrlLine(models.TransientModel):
    _name = 'pi.content.url.line'
    _description = 'Baris URL Tempelan'

    wizard_id = fields.Many2one('pi.content.url.wizard', required=True, ondelete='cascade')
    include = fields.Boolean('Simpan')
    raw = fields.Char('Baris', readonly=True)
    product_id = fields.Many2one('product.template', 'Produk')
    website_id = fields.Many2one('pi.website', 'Website')
    url = fields.Char('URL')
    confidence = fields.Selection(CONF, 'Keyakinan Produk', readonly=True)
    note = fields.Char('Keterangan', readonly=True)
